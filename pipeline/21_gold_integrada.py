"""Passo 21 (gold) - Tabela integrada: cobertura vacinal x casos de sarampo, por UF e município e ano.

É a tabela que a análise visual (notebook 12) usa para cruzar as duas
fontes. Não baixa nem trata nada: só junta tabelas que já estão na gold.

Entrada (tudo em data/gold/):
    demografia/gold_serie_cobertura_uf_ano          cobertura D1/D2 por UF e Brasil, 1994-hoje (passo 19)
    demografia/gold_cobertura_nominal_municipio_ano cobertura municipal 2020+ (passo 19)
    demografia/gold_populacao_{uf,municipio}_ano    população total e <5 anos (passo 19)
    sipni_historico/gold_hist_cobertura_municipio_ano  cobertura municipal 1994-2019 (passo 13)
    sinan/gold_serie_casos_obitos_uf_ano            casos e óbitos por UF, 1990-hoje (passo 20)
    sinan/gold_sinan_notificacoes                   casos por município de residência, 2007+ (passo 11)
    ibge/uf_meta.json                               sigla, nome e região de cada UF
e data/referencia/ (perfil social, só por UF):
    ibge_renda_gini_uf_2024_2025.csv                renda domiciliar per capita e Gini (PNAD Contínua)
    tse_eleicao_2022_2turno_uf.csv                  votos válidos no 2º turno presidencial de 2022

Definições (as mesmas da validação, passo 14):
    caso confirmado = classificacao_final 1, por ano de notificação e município de residência
                      (de notificação, se a residência está vazia)
    incidência      = casos confirmados / população total x 100 mil
    abandono        = (cobertura D1 - cobertura D2) / cobertura D1 x 100  (equivale a
                      (doses D1 - doses D2) / doses D1, pois o denominador é o mesmo)
    meta            = cobertura >= 95% (meta do PNI para sarampo, ligada à imunidade de rebanho)
    defasagens      = cobertura do ano anterior e média dos 3 anos anteriores, para olhar a
                      cobertura "antes" dos casos
Cobertura municipal: CPNI (1994-2016; D2 só a partir de 2013), TabNet (2017-2022) e base nominal (2023+). Ela usa o
local de aplicação da dose e por isso passa de 100% em muitos municípios: o valor é mantido
como veio, e o corte visual fica para as figuras.
População de 2026: ainda não há estimativa; usa a de 2025 (coluna populacao_ano_referencia).

Saída: data/gold/integrada/
    gold_integrada_uf_ano          nível (brasil, uf) x ano, 1994-hoje
    gold_integrada_municipio_ano   município x ano, 2007-hoje (anos com SINAN)
    gold_perfil_social_uf          uma linha por UF: renda, Gini e voto (referências externas)
Uso:   python pipeline/21_gold_integrada.py
"""

import json
from functools import partial

import numpy as np
import pandas as pd

import config
from comum.gold import salvar_tabela

GOLD_DIR = config.GOLD_INTEGRADA
META = 95.0
ANO_INICIO_SINAN = 2007
ANO_INICIO_COBERTURA = 1994
ANOS_TABNET = range(2017, 2023)  # cobertura municipal oficial do TabNet, como a série por UF (passo 19)
ANO_RENDA = 2024  # ano de referência da renda e do Gini (o de 2025 também está no CSV)


# .parquet + .csv, gravação atômica (comum/gold.py)
salvar = partial(salvar_tabela, GOLD_DIR)

def meta_ufs() -> pd.DataFrame:
    ufs = json.loads((config.GOLD / "ibge" / "uf_meta.json").read_text(encoding="utf-8"))
    return pd.DataFrame({
        "codigo_uf": [str(u["id"]) for u in ufs],
        "uf": [u["sigla"] for u in ufs],
        "nome_uf": [u["nome"] for u in ufs],
        "regiao": [u["regiao"]["nome"] for u in ufs],
    })


def populacao(nivel: str) -> pd.DataFrame:
    """População total e <5 anos por ano; o último ano (sem estimativa) repete o mais recente."""
    chave = "codigo_uf" if nivel == "uf" else "codigo_municipio"
    p = pd.read_parquet(config.GOLD_DEMOGRAFIA / f"gold_populacao_{nivel}_ano.parquet",
                        columns=["ano", chave, "populacao_total", "populacao_menor_5"])
    p = p.groupby(["ano", chave], as_index=False)[["populacao_total", "populacao_menor_5"]].sum()
    p["populacao_ano_referencia"] = p["ano"]
    ultimo = int(p["ano"].max())
    extras = [p[p["ano"] == ultimo].assign(ano=a) for a in range(ultimo + 1, config.DATA_CORTE.year + 1)]
    return pd.concat([p, *extras], ignore_index=True)


def casos_municipio() -> pd.DataFrame:
    g = pd.read_parquet(config.GOLD / "sinan" / "gold_sinan_notificacoes.parquet",
                        columns=["ano_notificacao", "municipio_residencia", "municipio_notificacao",
                                 "classificacao_final", "evolucao_caso"])
    c = g[g["classificacao_final"] == 1].copy()
    c["obito"] = (c["evolucao_caso"] == 2).fillna(False).astype(int)
    c["codigo_municipio"] = c["municipio_residencia"].fillna(c["municipio_notificacao"]).astype("string")
    c = c[c["codigo_municipio"].notna()]
    return (c.groupby(["ano_notificacao", "codigo_municipio"])
            .agg(casos_confirmados=("obito", "size"), obitos=("obito", "sum"))
            .reset_index().rename(columns={"ano_notificacao": "ano"}))


def cobertura_municipio() -> pd.DataFrame:
    """Cobertura D1/D2 por município e ano, 1994-hoje, com as fontes da série por UF (passo 19):
    CPNI do FTP até 2016, TabNet em 2017-2022 e base nominal a partir de 2023. O CPNI do FTP de
    2017-2019 é um retrato antigo (em 2017 difere do TabNet em 96% dos municípios; 2019 incompleto)."""
    h = pd.read_parquet(config.GOLD / "sipni_historico" / "gold_hist_cobertura_municipio_ano.parquet")
    h = h[h["ano"] < ANOS_TABNET.start]
    # Alguns municípios têm mais de uma linha do indicador no mesmo ano: soma doses e população.
    d1 = (h[h["indicador_d1_sarampo"]].groupby(["ano", "codigo_municipio"], as_index=False)
          [["doses_aplicadas", "populacao_alvo"]].sum())
    d1["cobertura_d1_percentual"] = 100 * d1["doses_aplicadas"] / d1["populacao_alvo"].replace(0, np.nan)
    d2 = (h[h["codigo_imunobiologico"] == "098"].groupby(["ano", "codigo_municipio"], as_index=False)
          [["doses_aplicadas", "populacao_alvo"]].sum())
    d2["cobertura_d2_percentual"] = 100 * d2["doses_aplicadas"] / d2["populacao_alvo"].replace(0, np.nan)
    hist = d1[["ano", "codigo_municipio", "cobertura_d1_percentual"]].merge(
        d2[["ano", "codigo_municipio", "cobertura_d2_percentual"]], on=["ano", "codigo_municipio"], how="left")
    hist["fonte_cobertura"] = "SI-PNI agregado (CPNI)"

    t = pd.read_csv(config.REFERENCIA / "tabnet_cobertura_municipio_ano.csv",
                    dtype={"codigo_municipio": str})
    t = (t[t["ano"].isin(ANOS_TABNET)]
         .pivot_table(index=["ano", "codigo_municipio"], columns="indicador", values="cobertura_percentual")
         .rename(columns={"triplice_viral_d1": "cobertura_d1_percentual", "triplice_viral_d2": "cobertura_d2_percentual"})
         .reset_index().assign(fonte_cobertura="TabNet (cobertura oficial)"))
    t.columns.name = None

    n = pd.read_parquet(config.GOLD_DEMOGRAFIA / "gold_cobertura_nominal_municipio_ano.parquet")
    n = n[(n["ano"] > ANOS_TABNET.stop - 1) & ~n["codigo_municipio"].str.endswith("0000")]  # 0000 = ignorado
    n = n[["ano", "codigo_municipio", "cobertura_d1_percentual", "cobertura_d2_percentual"]].assign(
        fonte_cobertura="SI-PNI/RNDS nominal + SINASC")
    cob = pd.concat([hist, t, n], ignore_index=True)
    cob["codigo_municipio"] = cob["codigo_municipio"].astype("string")
    for c in ["cobertura_d1_percentual", "cobertura_d2_percentual"]:
        cob[c] = cob[c].round(2)
    cob["observacao_cobertura"] = pd.Series(pd.NA, index=cob.index, dtype="string")
    cob.loc[cob["ano"] == config.DATA_CORTE.year, "observacao_cobertura"] = "ano parcial"
    return cob


def acrescentar_derivados(df: pd.DataFrame, chave: str) -> pd.DataFrame:
    """Incidência, abandono, meta e coberturas defasadas (ordenando por chave e ano)."""
    df = df.sort_values([chave, "ano"]).reset_index(drop=True)
    df["incidencia_100mil"] = (1e5 * df["casos_confirmados"] / df["populacao_total"].replace(0, np.nan)).round(3)
    d1, d2 = df["cobertura_d1_percentual"], df["cobertura_d2_percentual"]
    df["abandono_percentual"] = (100 * (d1 - d2) / d1.replace(0, np.nan)).round(2)
    df["meta_d1_atingida"] = (d1 >= META).where(d1.notna()).astype("boolean")
    df["meta_d2_atingida"] = (d2 >= META).where(d2.notna()).astype("boolean")
    # Defasagem pelo ano de calendário (não pela linha anterior), para não pular anos sem dado.
    base = df[[chave, "ano", "cobertura_d1_percentual"]]
    ant = base.assign(ano=base["ano"] + 1).rename(columns={"cobertura_d1_percentual": "cobertura_d1_ano_anterior"})
    df = df.merge(ant, on=[chave, "ano"], how="left")
    anteriores = [base.assign(ano=base["ano"] + k) for k in (1, 2, 3)]
    media = (pd.concat(anteriores).groupby([chave, "ano"])["cobertura_d1_percentual"]
             .agg(["mean", "count"]).reset_index())
    media = media[media["count"] == 3].rename(columns={"mean": "cobertura_d1_media_3_anos_anteriores"})
    df = df.merge(media[[chave, "ano", "cobertura_d1_media_3_anos_anteriores"]], on=[chave, "ano"], how="left")
    df["cobertura_d1_media_3_anos_anteriores"] = df["cobertura_d1_media_3_anos_anteriores"].round(2)
    df["ano_parcial"] = df["ano"] == config.DATA_CORTE.year
    return df


def tabela_municipio(ufs: pd.DataFrame) -> pd.DataFrame:
    cob = cobertura_municipio()
    pop = populacao("municipio")
    casos = casos_municipio()
    anos = range(ANO_INICIO_COBERTURA, config.DATA_CORTE.year + 1)
    validos = pd.concat([cob["codigo_municipio"], pop["codigo_municipio"]]).dropna()
    validos = validos[~validos.str.endswith("0000")]
    municipios = pd.Index(sorted(set(validos)), dtype="string")
    fora = casos[~casos["codigo_municipio"].isin(municipios)]
    if len(fora):
        print(f"casos com município fora da malha (ignorados na tabela municipal): {int(fora['casos_confirmados'].sum())}")
    grade = pd.MultiIndex.from_product([anos, municipios], names=["ano", "codigo_municipio"]).to_frame(index=False)
    df = (grade.merge(cob, on=["ano", "codigo_municipio"], how="left")
          .merge(pop, on=["ano", "codigo_municipio"], how="left")
          .merge(casos, on=["ano", "codigo_municipio"], how="left"))
    # Município sem caso no SINAN num ano com SINAN = 0 casos; antes de 2007 não há dado municipal.
    sinan = df["ano"] >= ANO_INICIO_SINAN
    for c in ["casos_confirmados", "obitos"]:
        df[c] = df[c].where(~sinan, df[c].fillna(0)).astype("Int64")
    df = acrescentar_derivados(df, "codigo_municipio")
    df = df[(df["ano"] >= ANO_INICIO_SINAN)
            & (df["populacao_total"].notna() | df["cobertura_d1_percentual"].notna())]
    df["codigo_uf"] = df["codigo_municipio"].str[:2]
    df = df.merge(ufs[["codigo_uf", "uf", "regiao"]], on="codigo_uf", how="left")
    colunas = ["ano", "codigo_municipio", "codigo_uf", "uf", "regiao", "populacao_total", "populacao_menor_5",
               "populacao_ano_referencia", "cobertura_d1_percentual", "cobertura_d2_percentual",
               "abandono_percentual", "meta_d1_atingida", "meta_d2_atingida", "cobertura_d1_ano_anterior",
               "cobertura_d1_media_3_anos_anteriores", "fonte_cobertura", "observacao_cobertura",
               "casos_confirmados", "obitos", "incidencia_100mil", "ano_parcial"]
    df = df[colunas].sort_values(["ano", "codigo_municipio"]).reset_index(drop=True)
    for c in ["populacao_total", "populacao_menor_5", "populacao_ano_referencia"]:
        df[c] = df[c].astype("Int64")
    return df


def tabela_uf(ufs: pd.DataFrame, mun: pd.DataFrame) -> pd.DataFrame:
    cob = pd.read_parquet(config.GOLD_DEMOGRAFIA / "gold_serie_cobertura_uf_ano.parquet")
    cob = cob.pivot_table(index=["ano", "codigo_uf"], columns="dose", values="cobertura_percentual").reset_index()
    cob = cob.rename(columns={"d1": "cobertura_d1_percentual", "d2": "cobertura_d2_percentual"})
    fonte = (pd.read_parquet(config.GOLD_DEMOGRAFIA / "gold_serie_cobertura_uf_ano.parquet")
             .query("dose == 'd1'")[["ano", "codigo_uf", "fonte"]].rename(columns={"fonte": "fonte_cobertura"}))
    cob = cob.merge(fonte, on=["ano", "codigo_uf"], how="left")

    sigla_codigo = dict(zip(ufs["uf"], ufs["codigo_uf"])) | {"BR": "00"}
    casos = pd.read_parquet(config.GOLD / "sinan" / "gold_serie_casos_obitos_uf_ano.parquet")
    casos["codigo_uf"] = casos["codigo"].map(sigla_codigo)
    casos = casos[["ano", "codigo_uf", "casos_confirmados", "obitos", "casos_oficial_ms", "fonte"]].rename(
        columns={"fonte": "fonte_casos"})

    pop = populacao("uf")
    # Grade completa (UFs e Brasil x anos): uma UF sem cobertura num ano continua com os casos.
    grade = pd.MultiIndex.from_product(
        [range(ANO_INICIO_COBERTURA, config.DATA_CORTE.year + 1), list(ufs["codigo_uf"]) + ["00"]],
        names=["ano", "codigo_uf"]).to_frame(index=False)
    df = (grade.merge(cob, on=["ano", "codigo_uf"], how="left").merge(pop, on=["ano", "codigo_uf"], how="left")
          .merge(casos, on=["ano", "codigo_uf"], how="left"))
    df = acrescentar_derivados(df, "codigo_uf")

    # Visão municipal resumida por UF: quantos municípios bateram a meta e quantos tiveram caso.
    m = mun.assign(tem_caso=mun["casos_confirmados"] > 0, com_cobertura=mun["cobertura_d1_percentual"].notna())
    resumo = []
    for chave, grupo in [("codigo_uf", m), (None, m.assign(codigo_uf="00"))]:
        r = grupo.groupby(["ano", "codigo_uf"]).agg(
            municipios=("codigo_municipio", "size"),
            municipios_com_cobertura=("com_cobertura", "sum"),
            municipios_meta_d1=("meta_d1_atingida", "sum"),
            municipios_com_caso=("tem_caso", "sum")).reset_index()
        resumo.append(r)
    resumo = pd.concat(resumo, ignore_index=True)
    resumo["pct_municipios_meta_d1"] = (100 * resumo["municipios_meta_d1"]
                                        / resumo["municipios_com_cobertura"].replace(0, np.nan)).round(2)
    df = df.merge(resumo, on=["ano", "codigo_uf"], how="left")

    df = df.merge(ufs, on="codigo_uf", how="left")
    df["nivel"] = np.where(df["codigo_uf"] == "00", "brasil", "uf")
    df.loc[df["nivel"] == "brasil", ["uf", "nome_uf", "regiao"]] = ["BR", "Brasil", "Brasil"]
    df["observacao_cobertura"] = pd.Series(pd.NA, index=df.index, dtype="string")
    df.loc[df["ano"] == config.DATA_CORTE.year, "observacao_cobertura"] = "ano parcial"
    colunas = ["nivel", "ano", "codigo_uf", "uf", "nome_uf", "regiao", "populacao_total", "populacao_menor_5",
               "populacao_ano_referencia", "cobertura_d1_percentual", "cobertura_d2_percentual",
               "abandono_percentual", "meta_d1_atingida", "meta_d2_atingida", "cobertura_d1_ano_anterior",
               "cobertura_d1_media_3_anos_anteriores", "fonte_cobertura", "observacao_cobertura",
               "casos_confirmados", "obitos", "casos_oficial_ms", "incidencia_100mil", "fonte_casos",
               "municipios", "municipios_com_cobertura", "municipios_meta_d1", "pct_municipios_meta_d1",
               "municipios_com_caso", "ano_parcial"]
    df = df[colunas]
    df["ordem"] = (df["nivel"] == "uf").astype(int)
    df = df.sort_values(["ordem", "uf", "ano"]).drop(columns="ordem").reset_index(drop=True)
    for c in ["populacao_total", "populacao_menor_5", "populacao_ano_referencia", "municipios",
              "municipios_com_cobertura", "municipios_meta_d1", "municipios_com_caso"]:
        df[c] = df[c].astype("Int64")
    return df


def perfil_social(ufs: pd.DataFrame) -> pd.DataFrame:
    ref = config.REFERENCIA
    renda = pd.read_csv(ref / "ibge_renda_gini_uf_2024_2025.csv", dtype={"codigo_uf": str})
    renda = renda[(renda["nivel"] == "uf") & (renda["ano"] == ANO_RENDA)]
    renda = renda[["uf", "renda_per_capita_reais", "indice_gini"]].assign(ano_renda=ANO_RENDA)
    voto = pd.read_csv(ref / "tse_eleicao_2022_2turno_uf.csv")
    voto = voto[voto["nivel"] == "uf"][["uf", "pct_lula_pt", "pct_bolsonaro_pl"]]
    voto = voto.rename(columns={"pct_lula_pt": "pct_lula_2022", "pct_bolsonaro_pl": "pct_bolsonaro_2022"})
    df = ufs.merge(renda, on="uf", how="left").merge(voto, on="uf", how="left")
    return df.sort_values("uf").reset_index(drop=True)


def main() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    ufs = meta_ufs()
    mun = tabela_municipio(ufs)
    uf = tabela_uf(ufs, mun)
    salvar("gold_integrada_municipio_ano", mun)
    salvar("gold_integrada_uf_ano", uf)
    salvar("gold_perfil_social_uf", perfil_social(ufs))
    br = uf[uf["nivel"] == "brasil"].set_index("ano")
    print(br.loc[2012:, ["cobertura_d1_percentual", "cobertura_d2_percentual", "casos_confirmados",
                         "incidencia_100mil", "pct_municipios_meta_d1", "municipios_com_caso"]].to_string())


if __name__ == "__main__":
    main()
