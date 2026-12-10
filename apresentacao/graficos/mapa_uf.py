"""Mapa de incidência mensal de sarampo por UF (slide interativo da apresentação).

Gera o mapa do Plotly e a barra de controle (recorte, animação e pequenos múltiplos),
cujo código de navegador fica em mapa_uf.js.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from IPython.display import HTML, display
from plotly.colors import sample_colorscale

GOLD = Path(__file__).resolve().parents[2] / "data" / "gold"
NOMES_MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
RECORTE_INICIAL = ("2018-01", "2020-12")


def rotulo(m):
    return f"{NOMES_MES[int(m[5:]) - 1]}/{m[:4]}"


def para_d3(geom):
    # O Plotly desenha mapas com o d3-geo, que espera o anel externo em sentido horário.
    def area(anel):
        x, y = np.asarray(anel)[:, 0], np.asarray(anel)[:, 1]
        return 0.5 * float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))
    for poligono in poligonos(geom):
        for k, anel in enumerate(poligono):
            if (area(anel) > 0) == (k == 0):
                anel.reverse()


def poligonos(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def arredondar(coords, casas=2):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], casas), round(coords[1], casas)]
    return [arredondar(c, casas) for c in coords]


def cor_hex(rgb):
    r, g, b = (int(float(v)) for v in rgb[4:-1].split(","))
    return f"#{r:02x}{g:02x}{b:02x}"


def caminho_svg(geom):
    # Projeção equirretangular simples (a mesma do mapa do Plotly), em graus
    return "".join("M" + "L".join(f"{x:.2f},{-y:.2f}" for x, y in anel) + "Z"
                   for poligono in poligonos(geom) for anel in poligono)


def carregar_malha():
    geo = json.loads((GOLD / "ibge" / "uf.json").read_text(encoding="utf-8"))
    for f in geo["features"]:
        f["geometry"]["coordinates"] = arredondar(f["geometry"]["coordinates"])
        para_d3(f["geometry"])
        f["id"] = f["properties"]["codarea"]
    return geo


def mostrar(recorte_inicial=RECORTE_INICIAL):
    """Mostra o mapa e a barra de controle na saída da célula."""
    uf_mes = pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_mes.parquet")
    uf_mes = uf_mes[uf_mes["nivel"] == "uf"]
    geo = carregar_malha()
    ids = [f["id"] for f in geo["features"]]
    meses = sorted(uf_mes["ano_mes"].unique())

    # Matrizes mês × UF (na ordem de `ids`), usadas pelo mapa animado e pelos pequenos múltiplos
    tab = uf_mes.pivot_table(index="ano_mes", columns="codigo_uf",
                             values=["casos_confirmados", "incidencia_100mil"])
    casos = tab["casos_confirmados"].reindex(index=meses, columns=ids).fillna(0).astype(int)
    inc = tab["incidencia_100mil"].reindex(index=meses, columns=ids).fillna(0).astype(float)
    z = np.log10(inc.clip(lower=0.01))  # escala log: 0,01 a 100 casos por 100 mil
    nomes = uf_mes.drop_duplicates("codigo_uf").set_index("codigo_uf")["nome_uf"].reindex(ids)
    cores = [[cor_hex(c) for c in sample_colorscale("Purples", ((linha + 2) / 4).clip(0, 1).tolist())]
             for linha in z.to_numpy()]

    pontos = np.array([p for f in geo["features"] for pol in poligonos(f["geometry"])
                       for anel in pol for p in anel])
    caixa = [pontos[:, 0].min(), -pontos[:, 1].max(), np.ptp(pontos[:, 0]), np.ptp(pontos[:, 1])]

    i0 = meses.index(recorte_inicial[0])
    fig = go.Figure(go.Choropleth(
        geojson=geo, locations=ids, z=z.iloc[i0], customdata=np.c_[casos.iloc[i0], inc.iloc[i0]],
        hovertext=nomes, hovertemplate="<b>%{hovertext}</b><br>%{customdata[0]} casos<br>"
                                       "%{customdata[1]:.2f} por 100 mil<extra></extra>",
        colorscale="Purples", zmin=-2, zmax=2, marker_line_color="#c8c8c8", marker_line_width=0.6,
        colorbar=dict(title="casos por<br>100 mil hab.", tickvals=[-2, -1, 0, 1, 2],
                      ticktext=["0 a 0,01", "0,1", "1", "10", "100"], len=0.8)))
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(template="simple_white", width=1150, height=470, margin=dict(l=0, r=0, t=10, b=0),
                      font=dict(size=14), separators=",.")
    fig.show(config={"displayModeBar": False})  # sem a barra do Plotly, como nos pequenos múltiplos

    dados = dict(
        meses=meses, rotulos=[rotulo(m) for m in meses], recorte=[i0, meses.index(recorte_inicial[1])],
        nomes=nomes.tolist(), caminhos=[caminho_svg(f["geometry"]) for f in geo["features"]], caixa=caixa,
        z=z.round(3).to_numpy().tolist(), casos=casos.to_numpy().tolist(), inc=inc.round(2).to_numpy().tolist(),
        cores=cores, legenda=[cor_hex(c) for c in sample_colorscale("Purples", np.linspace(0, 1, 9).tolist())])

    # Barra com recorte (início e fim), animação e pequenos múltiplos: ver mapa_uf.js
    script = Path(__file__).with_name("mapa_uf.js").read_text(encoding="utf-8")
    display(HTML('<div class="mapa-uf"></div><script>'
                 + script.replace("__DADOS__", json.dumps(dados, separators=(",", ":"))) + "</script>"))
