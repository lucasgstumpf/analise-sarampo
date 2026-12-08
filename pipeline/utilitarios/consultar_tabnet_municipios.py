"""Consulta a cobertura vacinal oficial por município no TabNet e grava como referência.

Por que existe: o CPNI do FTP (passo 02) é um retrato antigo para 2017-2019. Até 2016 ele bate
com o TabNet em 100% dos municípios. Em 2017 difere em 96% deles (mediana de 5,8 p.p.), e o de
2019 está incompleto. Com esta referência, a cobertura municipal do passo 21 usa as mesmas fontes
da série por UF do passo 19: CPNI até 2016, TabNet em 2017-2022 e base nominal depois.

Fonte: TabNet "Imunizações - Cobertura - Brasil" (bd_pni/cpnibr.def), o mesmo de consultar_tabnet.py
Parâmetros: Linha = Município | Coluna = Ano | Medida = o indicador | Anos = ANOS | sem filtros
Indicadores: Tríplice Viral D1 (021) e Tríplice Viral D2 (098)

Saída: data/referencia/fontes/tabnet_cpni_municipio_{indicador}_{AAAA-MM-DD}.csv  (CSVs como vieram)
       data/referencia/tabnet_cobertura_municipio_ano.csv
           indicador, codigo_imunobiologico, codigo_municipio, ano, cobertura_percentual, consultado_em
Uso:   python pipeline/utilitarios/consultar_tabnet_municipios.py
"""

import csv
import hashlib
import io
import re
import urllib.parse
from datetime import date

import consultar_tabnet as tabnet  # mesmo diretório: baixar(), opcao(), BASE, DEF, REFERENCIA

ANOS = range(2017, 2023)
INDICADORES = {"Tríplice Viral  D1": ("triplice_viral_d1", "021"), "Tríplice Viral  D2": ("triplice_viral_d2", "098")}


def consultar(pagina: str, rotulo: str) -> bytes:
    op = lambda sel, rot: tabnet.opcao(pagina, sel, rot)  # noqa: E731
    campos = ([("Linha", op("Linha", "Município")), ("Coluna", op("Coluna", "Ano")),
               ("Incremento", op("Incremento", rotulo))]
              + [("PAno", f"{a}|{a}|4") for a in ANOS]
              + [("SRegião", "TODAS_AS_CATEGORIAS__"), ("SUnidade da Federação", "TODAS_AS_CATEGORIAS__"),
                 ("formato", "table"), ("mostre", "Mostra")])
    resposta = tabnet.baixar(tabnet.BASE + "webtabx.exe?" + tabnet.DEF,
                             urllib.parse.urlencode(campos, encoding="latin-1").encode())
    link = re.search(rb'HREF=(csv/[^>\s]+\.csv)', resposta, re.I)
    if not link:
        raise RuntimeError(f"o TabNet não devolveu o CSV de {rotulo!r}")
    return tabnet.baixar(tabnet.BASE + link.group(1).decode())


def main() -> None:
    hoje = date.today().isoformat()
    (tabnet.REFERENCIA / "fontes").mkdir(parents=True, exist_ok=True)
    pagina = tabnet.baixar(tabnet.BASE + "dhdat.exe?" + tabnet.DEF).decode("latin-1")
    saida = []
    for rotulo, (nome, codigo) in INDICADORES.items():
        bruto = consultar(pagina, rotulo)
        arquivo = tabnet.REFERENCIA / "fontes" / f"tabnet_cpni_municipio_{nome}_{hoje}.csv"
        arquivo.write_bytes(bruto)
        print(f"{arquivo.name}: {len(bruto)} bytes, sha256 {hashlib.sha256(bruto).hexdigest()}")
        linhas = list(csv.reader(io.StringIO(bruto.decode("latin-1")), delimiter=";"))
        cab = [c.strip() for c in linhas[0]]
        municipios = 0
        for linha in linhas[1:]:
            if not linha or not re.match(r"\d{6} ", linha[0]):
                continue
            municipios += 1
            for ano, valor in zip(cab[1:], linha[1:]):
                if not re.fullmatch(r"\d{4}", ano) or valor.strip() in ("", "-"):
                    continue
                saida.append({"indicador": nome, "codigo_imunobiologico": codigo, "codigo_municipio": linha[0][:6],
                              "ano": int(ano), "consultado_em": hoje,
                              "cobertura_percentual": float(valor.replace(".", "").replace(",", "."))})
        print(f"  {nome}: {municipios} municípios")
    destino = tabnet.REFERENCIA / "tabnet_cobertura_municipio_ano.csv"
    with destino.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["indicador", "codigo_imunobiologico", "codigo_municipio", "ano",
                                         "cobertura_percentual", "consultado_em"], lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(saida, key=lambda r: (r["indicador"], r["ano"], r["codigo_municipio"])))
    print(f"{destino.name}: {len(saida)} linhas")


if __name__ == "__main__":
    main()
