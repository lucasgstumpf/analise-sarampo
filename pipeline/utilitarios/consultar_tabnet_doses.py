"""Consulta as doses aplicadas mensais por UF no TabNet do DATASUS e grava como referência.

Por que existe: o arquivo DPNI de 2019 do FTP (passo 02) termina em maio de 2019, com maio
incompleto, e a base nominal do S3 (passo 03) só começa em janeiro de 2020. O TabNet "Imunizações -
Doses Aplicadas" tem os doze meses de 2019. Ele também abre as doses por faixa etária, o que dá a
cobertura D1/D2 mensal por UF até 2022 (os arquivos DPNI do FTP não têm idade).

Fonte: TabNet "Imunizações - Doses Aplicadas - Brasil" (bd_pni/dpnibr.def), SI-PNI/CGPNI/SVS/MS,
       http://tabnet.datasus.gov.br/cgi/dhdat.exe?bd_pni/dpnibr.def  (1994 a 2022)
Parâmetros: Linha = Unidade da Federação | Coluna = Ano/mês | Medida = Doses_aplicadas
            Períodos = ANO_INICIO a ANO_FIM | filtros de imunobiológico, dose e faixa etária abaixo
            (UF = UF do município de aplicação, como no DPNI e na cobertura do passo 19)
Indicadores:
    doses_componente_sarampo   todas as vacinas com componente sarampo, todas as doses e idades
                               (mesma lista do passo 13: SCR, SCRV, SR e monovalente, com campanhas)
    scr_homens_mulheres        SCR em homens (70) e em mulheres em idade fértil (57): a partir de 2017
                               fica de fora da linha anterior e tem de ser somada (ver abaixo)
    scr_d1_1_ano               Tríplice Viral (SCR) 1ª dose, faixa "1 ano"   (numerador da D1)
    scr_d2_1_ano               Tríplice Viral (SCR) 2ª dose, faixa "1 ano"   (numerador da D2, com
    tetraviral_1_ano           Tetraviral e Quádrupla viral, faixa "1 ano"    a tetraviral: passo 19)

Saída: data/referencia/fontes/tabnet_dpni_{indicador}_{AAAA-MM-DD}.csv   (CSVs exportados, como vieram)
       data/referencia/tabnet_doses_uf_mes.csv
           indicador, codigo_uf, uf, ano_mes, doses, consultado_em
Uso:   python pipeline/utilitarios/consultar_tabnet_doses.py
       (é uma referência: rodar de novo cria arquivos novos em fontes/ com a data da consulta)
"""

import csv
import hashlib
import io
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

tabnet = __import__("consultar_tabnet")  # mesmo diretório: baixar(), opcao(), BASE
DEF = "bd_pni/dpnibr.def"
ANO_INICIO, ANO_FIM = 2007, 2022
COMPONENTE_SARAMPO = [  # rótulos do formulário; "Tríplice Viral (SCR)" já soma os códigos 21, 70 e 57
    "Sarampo", "Tríplice Viral (SCR)", "Dupla Viral (rotina) (SR)", "Tríplice Viral (implantação) (SRC)",
    "Tríplice Viral (seguimento) (SRC)", "Dupla Viral (mulheres idade fértil) (SR)",
    "Tríplice Viral (campanha) (SCR)", "Tríplice Viral (mulheres idade fértil camp) (SCR)",
    "Tríplice Viral (homens campanha) (SCR)", "Dupla Viral (mulheres idade fértil campanha) (SR)",
    "Dupla Viral (homens campanha) (SR)", "Dupla Viral (homens) (SR)",
    "Tetraviral (sarampo, rubéola, caxumbae varicela)", "Quadrupla viral",
]
# A partir de 2017 a opção "Tríplice Viral (SCR)" do TabNet deixa de somar os códigos 70 (homens) e
# 57 (mulheres em idade fértil), que só aparecem quando pedidos sozinhos. Até 2016 já estão nela.
SCR_HOMENS_MULHERES = ["Tríplice Viral (homens) (SCR)", "Tríplice Viral (mulheres idade fértil) (SCR)"]
TETRAVIRAL = ["Tetraviral (sarampo, rubéola, caxumbae varicela)", "Quadrupla viral"]
INDICADORES = {  # nome -> (imunobiológicos, dose, faixa etária); None = todas as categorias
    "doses_componente_sarampo": (COMPONENTE_SARAMPO, None, None),
    "scr_homens_mulheres": (SCR_HOMENS_MULHERES, None, None),
    "scr_d1_1_ano": (["Tríplice Viral (SCR)"], "1ª dose", "1 ano"),
    "scr_d2_1_ano": (["Tríplice Viral (SCR)"], "2ª dose", "1 ano"),
    "tetraviral_1_ano": (TETRAVIRAL, None, "1 ano"),
}
FILTROS_TERRITORIAIS = ["SRegião", "SUnidade da Federação", "SMunicípio", "SCapital", "SMicrorregião IBGE",
                        "SRegião Metropolitana - RIDE", "STerritório da Cidadania", "SMesorregião PNDR",
                        "SAmazônia Legal", "SSemiárido", "SFaixa de Fronteira", "SZona de Fronteira",
                        "SMunicípio de extrema pobreza", "SAno/mês"]
MESES = {m: i for i, m in enumerate(["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out",
                                     "Nov", "Dez"], start=1)}
REFERENCIA = config.RAIZ / "data" / "referencia"


def consultar(pagina: str, imunos: list[str], dose: str | None, faixa: str | None) -> bytes:
    op = lambda sel, rot: tabnet.opcao(pagina, sel, rot)  # noqa: E731
    campos = [("Linha", op("Linha", "Unidade da Federação")), ("Coluna", op("Coluna", "Ano/mês")),
              ("Incremento", op("Incremento", "Doses_aplicadas"))]
    campos += [("PAno", f"{a}|{a}|4") for a in range(ANO_INICIO, ANO_FIM + 1)]
    campos += [(s, "TODAS_AS_CATEGORIAS__") for s in FILTROS_TERRITORIAIS]
    campos += [("SImunobiológicos", op("SImunobiológicos", i)) for i in imunos]
    campos.append(("SDose", op("SDose", dose) if dose else "TODAS_AS_CATEGORIAS__"))
    campos.append(("SFaixa_Etária", op("SFaixa_Etária", faixa) if faixa else "TODAS_AS_CATEGORIAS__"))
    campos += [("formato", "table"), ("mostre", "Mostra")]
    resposta = tabnet.baixar(tabnet.BASE + "webtabx.exe?" + DEF,
                             urllib.parse.urlencode(campos, encoding="latin-1").encode())
    link = re.search(rb'HREF=(csv/[^>\s]+\.csv)', resposta, re.I)
    if not link:
        raise RuntimeError(f"o TabNet não devolveu o CSV de {imunos} {dose} {faixa}")
    return tabnet.baixar(tabnet.BASE + link.group(1).decode())


def main() -> None:
    hoje = date.today().isoformat()
    (REFERENCIA / "fontes").mkdir(parents=True, exist_ok=True)
    pagina = tabnet.baixar(tabnet.BASE + "dhdat.exe?" + DEF).decode("latin-1")
    saida = []
    for nome, (imunos, dose, faixa) in INDICADORES.items():
        bruto = consultar(pagina, imunos, dose, faixa)
        arquivo = REFERENCIA / "fontes" / f"tabnet_dpni_{nome}_{hoje}.csv"
        arquivo.write_bytes(bruto)
        print(f"{arquivo.name}: {len(bruto)} bytes, sha256 {hashlib.sha256(bruto).hexdigest()}")
        linhas = list(csv.reader(io.StringIO(bruto.decode("latin-1")), delimiter=";"))
        i = next(n for n, l in enumerate(linhas) if l and l[0].startswith("Unidade da Federa"))
        cab = [c.strip() for c in linhas[i]]
        meses = {}
        for j, c in enumerate(cab):
            m = re.fullmatch(r"(\d{4})/(\w{3})", c)
            if m:
                meses[j] = f"{m.group(1)}-{MESES[m.group(2)]:02d}"
        total_ufs = 0
        for l in linhas[i + 1:]:
            if not l or not re.match(r"\d{2} ", l[0].strip()):
                continue
            cod, nome_uf = l[0].strip().split(" ", 1)
            for j, ano_mes in meses.items():
                valor = l[j].strip()
                if valor in ("", "-"):
                    valor = "0"
                saida.append({"indicador": nome, "codigo_uf": cod, "uf": nome_uf, "ano_mes": ano_mes,
                              "doses": int(valor), "consultado_em": hoje})
            total_ufs += 1
        print(f"  {nome}: {total_ufs} UFs x {len(meses)} meses")
    destino = REFERENCIA / "tabnet_doses_uf_mes.csv"
    with destino.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["indicador", "codigo_uf", "uf", "ano_mes", "doses", "consultado_em"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(saida, key=lambda r: (r["indicador"], r["ano_mes"], r["codigo_uf"])))
    print(f"{destino.name}: {len(saida)} linhas")


if __name__ == "__main__":
    main()
