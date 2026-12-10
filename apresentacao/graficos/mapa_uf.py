"""Mapa de incidência mensal de sarampo por UF (slide interativo da apresentação).

Gera o mapa do Plotly e a barra de controle (recorte, animação e pequenos múltiplos),
cujo código de navegador fica em mapa_uf.js. Cores: classes de incidência do tema.
"""
import json
from pathlib import Path

import numpy as np
from IPython.display import HTML, display

from tema import (INCIDENCIA, casos_uf_mes, cor_classe, layout, malha_uf, mapa_uf, mostrar as mostrar_fig,
                  poligonos, rotulo_mes)

RECORTE_INICIAL = ("2018-01", "2020-12")


def caminho_svg(geom):
    # Projeção equirretangular simples (a mesma do mapa do Plotly), em graus
    return "".join("M" + "L".join(f"{x:.2f},{-y:.2f}" for x, y in anel) + "Z"
                   for poligono in poligonos(geom) for anel in poligono)


def mostrar(recorte_inicial=RECORTE_INICIAL):
    """Mostra o mapa e a barra de controle na saída da célula."""
    uf_mes = casos_uf_mes()  # mês de notificação, padrão da apresentação
    geo = malha_uf()
    ids = [f["id"] for f in geo["features"]]
    meses = sorted(uf_mes["ano_mes"].unique())

    # Matrizes mês × UF (na ordem de `ids`), usadas pelo mapa animado e pelos pequenos múltiplos
    tab = uf_mes.pivot_table(index="ano_mes", columns="codigo_uf",
                             values=["casos_confirmados", "incidencia_100mil"])
    casos = tab["casos_confirmados"].reindex(index=meses, columns=ids).fillna(0).astype(int)
    inc = tab["incidencia_100mil"].reindex(index=meses, columns=ids).fillna(0).astype(float)
    nomes = uf_mes.drop_duplicates("codigo_uf").set_index("codigo_uf")["nome_uf"].reindex(ids)
    cores = [cor_classe(linha, INCIDENCIA) for linha in inc.to_numpy()]
    classes = [[INCIDENCIA["cores"].index(c) + 0.5 for c in linha] for linha in cores]

    pontos = np.array([p for f in geo["features"] for pol in poligonos(f["geometry"])
                       for anel in pol for p in anel])
    caixa = [pontos[:, 0].min(), -pontos[:, 1].max(), np.ptp(pontos[:, 0]), np.ptp(pontos[:, 1])]

    i0 = meses.index(recorte_inicial[0])
    fig = mapa_uf(geo, inc.iloc[i0].set_axis(ids), INCIDENCIA, "casos por<br>100 mil hab.", hover=[""] * len(ids))
    fig.update_traces(customdata=np.c_[casos.iloc[i0], inc.iloc[i0]], hovertext=nomes,
                      hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]} casos<br>"
                                    "%{customdata[1]:.2f} por 100 mil<extra></extra>")
    layout(fig, altura=470, margin=dict(l=0, r=0, t=10, b=0))
    mostrar_fig(fig)

    dados = dict(
        meses=meses, rotulos=[rotulo_mes(m) for m in meses], recorte=[i0, meses.index(recorte_inicial[1])],
        nomes=nomes.tolist(), caminhos=[caminho_svg(f["geometry"]) for f in geo["features"]], caixa=caixa,
        z=classes, casos=casos.to_numpy().tolist(), inc=inc.round(2).to_numpy().tolist(), cores=cores,
        legenda=[[c, r] for c, r in zip(INCIDENCIA["cores"], INCIDENCIA["rotulos"])])

    # Barra com recorte (início e fim), animação e pequenos múltiplos: ver mapa_uf.js
    script = Path(__file__).with_name("mapa_uf.js").read_text(encoding="utf-8")
    display(HTML('<div class="mapa-uf"></div><script>'
                 + script.replace("__DADOS__", json.dumps(dados, separators=(",", ":"))) + "</script>"))
