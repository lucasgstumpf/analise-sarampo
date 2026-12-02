"""Passo 22 (gold) - Tabelas integradas por mês: casos de sarampo, doses aplicadas e cobertura móvel.

Complementa o passo 21 (por ano) para olhar o ritmo da vacinação e dos casos mês a mês. Não baixa
nem trata nada: só junta tabelas que já estão na gold.

Entrada (data/gold/ e uma referência):
    sinan/gold_sinan_notificacoes                 casos confirmados com datas, 2007+ (passo 11)
    data/referencia/tabnet_doses_uf_mes.csv       doses por UF de aplicação e mês, 2007-2022, TabNet
                                                  "Imunizações - Doses Aplicadas" (utilitarios/consultar_tabnet_doses.py)
    vacinacao/gold_estabelecimento                doses por UF do estabelecimento e mês, 2020+ (passo 09)
    demografia/gold_doses_d1_d2_nominal_uf_mes    D1/D2 em crianças de 1 ano por UF e mês, 2020+ (passo 19)
    vacinacao/gold_idade_dose                     doses por idade, dose e mês, Brasil, 2020+ (passo 09)
    demografia/gold_nascidos_vivos_uf_ano         nascidos vivos (SINASC) por UF e Brasil (passo 19)
    demografia/gold_populacao_uf_ano              população por UF e Brasil (passo 19)

Por que o TabNet até 2019: o arquivo DPNI de 2019 do FTP (passo 02) termina em maio de 2019, e a
base nominal (passo 03) começa em 2020. O TabNet tem os doze meses de 2019. De 2007 a 2016 ele bate
com o FTP em todas as UFs e meses; em 2017-2018 fica 0,3% e 1,9% acima (registros que chegaram
depois do arquivo do FTP).

Definições:
    mês do caso        = mês de início dos sintomas; se a data falta ou é incoerente (depois da
                         notificação ou mais de 90 dias antes dela), o mês da notificação
    caso confirmado    = classificacao_final 1, UF de residência (de notificação, se vazia)
    incidência mensal  = casos do mês / população do ano x 100 mil
    doses aplicadas    = todas as doses de vacinas com componente sarampo (SCR, SCRV, SR e
                         monovalente), todas as idades, por UF de aplicação. Inclui campanhas: é um
                         indicador de atividade de vacinação, não de cobertura. TabNet até 2019,
                         base nominal de 2020 em diante (coluna fonte_doses)
    doses por mil hab. = doses do mês / população do ano x 1.000
    cobertura móvel    = doses em crianças de 1 ano nos 12 meses que terminam no mês / nascidos
                         vivos do ano anterior x 100, com o numerador do passo 19 (D1 = SCR 1ª dose;
                         D2 = SCR 2ª dose + tetraviral) e a UF de aplicação. É a cobertura anual
                         recalculada a cada mês: em dezembro equivale à do ano. TabNet até 2022
                         (como a série anual do passo 19), base nominal de 2023 em diante (coluna
                         fonte_cobertura); a janela de 12 meses mistura as duas fontes em 2023.
                         D2 só a partir de 2013 (antes a 2ª dose não era aos 12-23 meses)
Lacunas (coluna observacao): 2020-12 abaixo do padrão na base nominal; o último mês é parcial;
casos ficam vazios depois do último mês com notificação no SINAN (não zero).

Saída: data/gold/integrada/
    gold_integrada_uf_mes          nível (brasil, uf) x mês, 2007-01 (início do SINAN) até o último mês com dados
                                   (com a data de corte de 08/11/2026: 2026-09, porque SINAN e base
                                   nominal vão só até setembro; outubro e novembro de 2026 ficam fora)
    gold_casos_municipio_mes       município de residência x mês com caso confirmado, 2007+
Uso:   python pipeline/22_gold_integrada_mes.py
"""

import importlib

import numpy as np
import pandas as pd

import config

GOLD_DIR = config.GOLD_INTEGRADA
SCR, SCRV = "Tríplice viral (SCR)", "Tetra viral (SCRV)"
ANO_MES_NOMINAL = "2020-01"             # doses aplicadas: TabNet antes, base nominal depois
ANO_MES_COBERTURA_NOMINAL = "2023-01"   # cobertura: TabNet até 2022, como a série anual do passo 19
DIAS_MAX_SINTOMA_ANTES = 90
passo21 = importlib.import_module("21_gold_integrada")


def casos() -> pd.DataFrame:
    """Um caso confirmado por linha, com mês, UF e município de residência."""
    g = pd.read_parquet(config.GOLD / "sinan" / "gold_sinan_notificacoes.parquet",
                        columns=["classificacao_final", "data_primeiros_sintomas", "data_notificacao",
                                 "municipio_residencia", "municipio_notificacao"])
    c = g[g["classificacao_final"] == 1].copy()
    antes = (c["data_notificacao"] - c["data_primeiros_sintomas"]).dt.days
    coerente = antes.between(0, DIAS_MAX_SINTOMA_ANTES).fillna(False)
    data = c["data_primeiros_sintomas"].where(coerente, c["data_notificacao"])
    c["ano_mes"] = data.dt.strftime("%Y-%m")
    c["data_do_mes"] = np.where(coerente, "inicio_sintomas", "notificacao")
    c["codigo_municipio"] = c["municipio_residencia"].fillna(c["municipio_notificacao"]).astype("string")
    c["codigo_uf"] = c["codigo_municipio"].str[:2]
    print(f"casos confirmados: {len(c):,} ({(~coerente).sum():,} pelo mês da notificação)", flush=True)
    return c[c["ano_mes"].notna()]


def tabnet() -> pd.DataFrame:
    """Referência do TabNet (doses por UF e mês) em formato largo, um indicador por coluna."""
    t = pd.read_csv(config.REFERENCIA / "tabnet_doses_uf_mes.csv", dtype={"codigo_uf": str})
    return t.pivot_table(index=["ano_mes", "codigo_uf"], columns="indicador", values="doses",
                         aggfunc="sum", fill_value=0).reset_index()


def doses_uf_mes(siglas: dict[str, str], t: pd.DataFrame) -> pd.DataFrame:
    """Doses aplicadas por UF de aplicação e mês: TabNet até 2019, nominal de 2020 em diante."""
    h = t[t["ano_mes"] < ANO_MES_NOMINAL].copy()
    # a partir de 2017 a SCR de homens e de mulheres em idade fértil vem à parte no TabNet
    extra = h["scr_homens_mulheres"].where(h["ano_mes"] >= "2017-01", 0)
    h["doses_aplicadas"] = h["doses_componente_sarampo"] + extra
    h = h[["ano_mes", "codigo_uf", "doses_aplicadas"]].assign(fonte_doses="TabNet (SI-PNI agregado)")
    n = pd.read_parquet(config.GOLD_VACINACAO / "gold_estabelecimento.parquet",
                        columns=["ano_mes", "uf_estabelecimento", "doses"])
    codigo = {s: c for c, s in siglas.items()}
    n["codigo_uf"] = n["uf_estabelecimento"].map(codigo)
    n = (n.dropna(subset=["codigo_uf"]).groupby(["ano_mes", "codigo_uf"], as_index=False)["doses"].sum()
         .rename(columns={"doses": "doses_aplicadas"}))
    n["fonte_doses"] = "SI-PNI nominal (RNDS)"
    return pd.concat([h, n], ignore_index=True)


def doses_1_ano(t: pd.DataFrame) -> pd.DataFrame:
    """D1 e D2 em crianças de 1 ano por UF e mês: TabNet até 2022, nominal (passo 19) depois.
    O Brasil vem do gold_idade_dose quando a tabela mensal do passo 19 ainda não existe."""
    tb = t[t["ano_mes"] < ANO_MES_COBERTURA_NOMINAL]
    tb = pd.DataFrame({"ano_mes": tb["ano_mes"], "codigo_uf": tb["codigo_uf"], "doses_d1": tb["scr_d1_1_ano"],
                       "doses_d2": tb["scr_d2_1_ano"] + tb["tetraviral_1_ano"], "fonte_cobertura": "TabNet"})
    arquivo = config.GOLD_DEMOGRAFIA / "gold_doses_d1_d2_nominal_uf_mes.parquet"
    if arquivo.exists():
        n = pd.read_parquet(arquivo)
        n = n[n["ano_mes"] >= ANO_MES_COBERTURA_NOMINAL]
        partes = [tb, n.assign(fonte_cobertura="SI-PNI nominal")]
    else:
        print(f"AVISO: {arquivo.name} não existe (rode o passo 19); cobertura móvel por UF só até 2022, "
              "Brasil a partir de 2023 pelo gold_idade_dose", flush=True)
        d = pd.read_parquet(config.GOLD_VACINACAO / "gold_idade_dose.parquet")
        d = d[(d["idade_paciente"] == 1) & (d["ano_mes"] >= ANO_MES_COBERTURA_NOMINAL)]
        d1 = (d["vacina_tipo"] == SCR) & (d["dose_grupo"] == "1ª dose")
        d2 = ((d["vacina_tipo"] == SCR) & (d["dose_grupo"] == "2ª dose")) | (d["vacina_tipo"] == SCRV)
        br = pd.DataFrame({"doses_d1": d["doses"].where(d1, 0).groupby(d["ano_mes"]).sum(),
                           "doses_d2": d["doses"].where(d2, 0).groupby(d["ano_mes"]).sum()}).reset_index()
        partes = [tb, br.assign(codigo_uf="00", fonte_cobertura="SI-PNI nominal")]
    return pd.concat(partes, ignore_index=True)


def cobertura_movel(df: pd.DataFrame) -> pd.DataFrame:
    """Soma de 12 meses das doses D1/D2 de cada nível / nascidos vivos do ano anterior x 100."""
    nv = pd.read_parquet(config.GOLD_DEMOGRAFIA / "gold_nascidos_vivos_uf_ano.parquet")
    nv = nv.set_index(["codigo_uf", "ano"])["nascidos_vivos"].astype(float)
    ultimo = int(nv.index.get_level_values("ano").max())
    df = df.sort_values(["codigo_uf", "ano_mes"]).copy()
    for dose in ["d1", "d2"]:
        movel = df.groupby("codigo_uf")[f"doses_{dose}_1_ano_mes"].transform(lambda s: s.rolling(12).sum())
        # população-alvo do ano anterior; se o SINASC desse ano ainda não existe, o mais recente
        alvo = [nv.get((uf, min(ano - 1, ultimo)), np.nan) for uf, ano in zip(df["codigo_uf"], df["ano"])]
        df[f"doses_{dose}_1_ano_12_meses"] = movel
        df[f"cobertura_{dose}_movel_12m"] = (movel / np.array(alvo) * 100).round(2)
    antes_d2 = df["ano_mes"] < "2013-12"  # a janela precisa de 12 meses de D2 (2013+)
    df.loc[antes_d2, ["doses_d2_1_ano_12_meses", "cobertura_d2_movel_12m"]] = np.nan
    return df


def tabela_uf_mes(ufs: pd.DataFrame, c: pd.DataFrame) -> pd.DataFrame:
    siglas = dict(zip(ufs["codigo_uf"], ufs["uf"]))
    t = tabnet()
    doses = doses_uf_mes(siglas, t)
    um_ano = doses_1_ano(t).rename(columns={"doses_d1": "doses_d1_1_ano_mes", "doses_d2": "doses_d2_1_ano_mes"})
    casos_uf = c.groupby(["ano_mes", "codigo_uf"]).size().rename("casos_confirmados").reset_index()
    casos_uf = casos_uf[casos_uf["codigo_uf"].isin(siglas)]
    ultima_notificacao = pd.read_parquet(config.GOLD / "sinan" / "gold_sinan_notificacoes.parquet",
                                         columns=["data_notificacao"])["data_notificacao"].max()

    fim = min(max(doses["ano_mes"].max(), casos_uf["ano_mes"].max()), config.DATA_CORTE.strftime("%Y-%m"))
    meses = pd.period_range(f"{passo21.ANO_INICIO_SINAN}-01", fim, freq="M").strftime("%Y-%m")
    base = pd.MultiIndex.from_product([meses, ufs["codigo_uf"]], names=["ano_mes", "codigo_uf"]).to_frame(index=False)
    df = (base.merge(doses, on=["ano_mes", "codigo_uf"], how="left")
          .merge(casos_uf, on=["ano_mes", "codigo_uf"], how="left")
          .merge(um_ano[um_ano["codigo_uf"] != "00"], on=["ano_mes", "codigo_uf"], how="left"))

    # Brasil = soma das UFs, com a fonte da UF
    soma = lambda s: s.sum(min_count=1)  # noqa: E731
    br = (df.groupby("ano_mes", as_index=False)
          .agg(doses_aplicadas=("doses_aplicadas", soma), casos_confirmados=("casos_confirmados", soma),
               doses_d1_1_ano_mes=("doses_d1_1_ano_mes", soma), doses_d2_1_ano_mes=("doses_d2_1_ano_mes", soma),
               fonte_doses=("fonte_doses", "first"), fonte_cobertura=("fonte_cobertura", "first")))
    br_nominal = um_ano[um_ano["codigo_uf"] == "00"].drop(columns="codigo_uf").set_index("ano_mes")
    # rename_axis: em algumas versões do pandas o .loc devolve o índice sem nome
    br = br.set_index("ano_mes").combine_first(br_nominal).loc[meses].rename_axis("ano_mes").reset_index()
    br["codigo_uf"] = "00"
    df = pd.concat([df.assign(nivel="uf"), br.assign(nivel="brasil")], ignore_index=True)

    df["ano"] = df["ano_mes"].str[:4].astype(int)
    df["mes"] = df["ano_mes"].str[5:].astype(int)
    # mês sem caso confirmado = 0, mas só até o mês da última notificação do SINAN
    com_sinan = df["ano_mes"] <= ultima_notificacao.strftime("%Y-%m")
    df["casos_confirmados"] = df["casos_confirmados"].where(~com_sinan, df["casos_confirmados"].fillna(0))

    pop = passo21.populacao("uf")
    pop = pop[pop["codigo_uf"].isin(siglas)][["ano", "codigo_uf", "populacao_total"]]
    pop_br = pop.groupby("ano", as_index=False)[["populacao_total"]].sum().assign(codigo_uf="00")
    pop = pd.concat([pop, pop_br], ignore_index=True)
    df = df.merge(pop, on=["ano", "codigo_uf"], how="left")
    df["incidencia_100mil"] = (df["casos_confirmados"] / df["populacao_total"] * 1e5).round(4)
    df["doses_por_mil_hab"] = (df["doses_aplicadas"] / df["populacao_total"] * 1e3).round(3)
    df = cobertura_movel(df)

    obs = pd.Series(pd.NA, index=df.index, dtype="string")
    obs[df["ano_mes"] == "2020-12"] = "doses abaixo do padrão na base nominal (menos de 30% da mediana em 16 UFs)"
    # Janela de 12 meses que cruza a troca de fonte: parte TabNet, parte nominal (que em 2022 ficava
    # ~7 p.p. acima do TabNet); o salto de dez/2022 para jan/2023 vem daí, não da vacinação.
    inicio = pd.Period(ANO_MES_COBERTURA_NOMINAL, "M")
    emenda = [str(inicio + k) for k in range(11)]
    obs[df["ano_mes"].isin(emenda)] = "cobertura móvel mistura TabNet e base nominal na janela de 12 meses"
    obs[df["ano_mes"] == df["ano_mes"].max()] = (
        f"último mês com dados (parcial: SINAN com notificações até {ultima_notificacao:%d/%m/%Y})")
    df["observacao"] = obs
    for col in ["fonte_doses", "fonte_cobertura"]:
        df[col] = df[col].astype("string")

    meta = pd.concat([ufs, pd.DataFrame([{"codigo_uf": "00", "uf": "BR", "nome_uf": "Brasil", "regiao": "Brasil"}])])
    df = df.merge(meta, on="codigo_uf", how="left")
    colunas = ["nivel", "ano_mes", "ano", "mes", "codigo_uf", "uf", "nome_uf", "regiao", "populacao_total",
               "casos_confirmados", "incidencia_100mil", "doses_aplicadas", "doses_por_mil_hab", "fonte_doses",
               "doses_d1_1_ano_mes", "doses_d2_1_ano_mes", "doses_d1_1_ano_12_meses", "cobertura_d1_movel_12m",
               "doses_d2_1_ano_12_meses", "cobertura_d2_movel_12m", "fonte_cobertura", "observacao"]
    return df[colunas].sort_values(["nivel", "codigo_uf", "ano_mes"])


def tabela_casos_municipio_mes(c: pd.DataFrame) -> pd.DataFrame:
    m = (c[c["codigo_municipio"].str.len() == 6]
         .groupby(["ano_mes", "codigo_uf", "codigo_municipio"])
         .agg(casos_confirmados=("data_do_mes", "size"),
              casos_pelo_inicio_sintomas=("data_do_mes", lambda s: int((s == "inicio_sintomas").sum())))
         .reset_index())
    return m.sort_values(["ano_mes", "codigo_municipio"])


def main() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    ufs = passo21.meta_ufs()
    c = casos()
    uf_mes = tabela_uf_mes(ufs, c)
    passo21.salvar("gold_integrada_uf_mes", uf_mes)
    passo21.salvar("gold_casos_municipio_mes", tabela_casos_municipio_mes(c))

    br = uf_mes[uf_mes["nivel"] == "brasil"].set_index("ano_mes")
    print("conferência (Brasil): casos por ano pelo mês do caso",
          br.groupby("ano")["casos_confirmados"].sum().loc[2018:2020].astype(int).to_dict())
    dez = br.loc[br.index.str.endswith("-12"), ["cobertura_d1_movel_12m", "cobertura_d2_movel_12m"]]
    print("cobertura móvel do Brasil em dezembro (equivale à anual):\n", dez.to_string())


if __name__ == "__main__":
    main()
