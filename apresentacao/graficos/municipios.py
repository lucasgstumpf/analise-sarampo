"""Visões por município: mapa bivariado (cobertura × incidência), superfície 3D e projeção PCA das trajetórias.

Todos a partir de gold_integrada_municipio_ano (cobertura D1 anual, casos e incidência por município).
"""
import json
from functools import lru_cache

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from tema import (GOLD, GRADE, INCIDENCIA, META, RAMPA_LARANJA, RAMPA_VIOLETA, TEXTO, TEXTO_2, br, classe,
                  cor_classe, escala_discreta, layout, malha_uf, para_d3, poligonos)


ANOS = (2008, 2026)

# ---------------------------------------------------------------- dados e malha
@lru_cache(maxsize=1)
def dados_municipios() -> pd.DataFrame:
    m = pd.read_parquet(GOLD / "integrada" / "gold_integrada_municipio_ano.parquet")
    nomes = pd.read_csv(GOLD / "vacinacao" / "dim_municipios.csv", dtype=str)
    m["municipio"] = m["codigo_municipio"].map(dict(zip(nomes.iloc[:, 0], nomes.iloc[:, 1].str.title())))
    return m


def _simplificar(anel, casas=2):
    pts = [(round(x, casas), round(y, casas)) for x, y in anel]
    saida = [pts[0]]
    for p in pts[1:]:
        if p != saida[-1]:
            saida.append(p)
    if len(saida) < 4:
        return None
    if saida[0] != saida[-1]:
        saida.append(saida[0])
    return [list(p) for p in saida]


@lru_cache(maxsize=1)
def malha_municipios_json() -> str:
    """GeoJSON dos municípios simplificado (2 casas decimais, ~1 km), com id = código de 6 dígitos."""
    g = json.loads((GOLD / "ibge" / "municipios.json").read_text(encoding="utf-8"))
    feats = []
    for f in g["features"]:
        polys = []
        for p in poligonos(f["geometry"]):
            aneis = [a for a in (_simplificar(anel) for anel in p) if a]
            if aneis:
                polys.append(aneis)
        if not polys:
            continue
        geom = {"type": "MultiPolygon", "coordinates": polys}
        para_d3(geom)
        feats.append({"type": "Feature", "id": f["properties"]["codarea"][:6], "properties": {}, "geometry": geom})
    return json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":"))


# ---------------------------------------------------------------- mapa bivariado
# Cobertura (linhas) × incidência no ano (colunas), 3 classes cada. Limites lastreados nos dados
# (calculados em limites_bivariados): cobertura = meta de 95% e a mediana dos municípios-ano abaixo da meta;
# incidência = zero e a mediana dos municípios-ano com casos. A cor mistura o laranja (cobertura abaixo
# da meta) com o violeta (incidência).
BIVARIADA = [  # [classe de cobertura][classe de incidência]
    ["#ecebe6", RAMPA_VIOLETA[1], RAMPA_VIOLETA[3]],
    [RAMPA_LARANJA[0], "#c8a6c4", "#6e3f8c"],
    [RAMPA_LARANJA[2], "#b2567a", "#3d1648"],
]


def limites_bivariados(m: pd.DataFrame) -> tuple[float, float]:
    """(corte de cobertura abaixo da meta, corte de incidência), a partir dos municípios-ano do período."""
    cob = m["cobertura_d1_percentual"]
    corte_cob = float(cob[cob < META].median())
    corte_inc = float(m.loc[m["casos_confirmados"] > 0, "incidencia_100mil"].median())
    return round(corte_cob, 1), round(corte_inc, 1)


def _classe_bivariada(cob, inc, corte_cob, corte_inc):
    c = np.where(np.isnan(cob), np.nan, np.where(cob >= META, 0, np.where(cob >= corte_cob, 1, 2)))
    i = np.where(inc >= corte_inc, 2, np.where(inc > 0, 1, 0))
    return np.where(np.isnan(c), np.nan, c * 3 + i)


def mapa_bivariado(ano_inicial=2019) -> go.Figure:
    m = dados_municipios()
    m = m[m["ano"].between(*ANOS)]
    corte_cob, corte_inc = limites_bivariados(m)
    cob_rot = ["≥ 95%", f"{br(corte_cob)}-95%", f"< {br(corte_cob)}%"]
    inc_rot = ["0", f"> 0 a {br(corte_inc)}", f"≥ {br(corte_inc)}"]
    geo = json.loads(malha_municipios_json())
    ids = [f["id"] for f in geo["features"]]
    anos = list(range(ANOS[0], ANOS[1] + 1))
    cores9 = [BIVARIADA[c][i] for c in range(3) for i in range(3)]

    base = m.drop_duplicates("codigo_municipio").set_index("codigo_municipio").reindex(ids)
    nomes = [f"<b>{n}</b> ({u})" for n, u in zip(base["municipio"].fillna("-"), base["uf"].fillna("-"))]

    def estado(a):
        d = m[m["ano"] == a].set_index("codigo_municipio").reindex(ids)
        cob = d["cobertura_d1_percentual"].to_numpy(dtype=float)
        inc = d["incidencia_100mil"].fillna(0).to_numpy(dtype=float)
        z = _classe_bivariada(cob, inc, corte_cob, corte_inc) + 0.5
        cd = np.c_[np.round(cob, 1), d["casos_confirmados"].fillna(0).astype(int), np.round(inc, 1)]
        return z, cd

    z0, c0 = estado(ano_inicial)
    fig = go.Figure(go.Choropleth(
        geojson=geo, locations=ids, z=z0, zmin=0, zmax=9, colorscale=escala_discreta(cores9), showscale=False,
        text=nomes, customdata=c0, marker_line_width=0,
        hovertemplate="%{text}<br>D1: %{customdata[0]}%<br>%{customdata[1]} casos "
                      "(%{customdata[2]} por 100 mil)<extra></extra>"))
    # contorno das UFs por cima
    fig.add_choropleth(geojson=malha_uf(), locations=[f["id"] for f in malha_uf()["features"]], z=[0] * 27,
                       colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]], showscale=False,
                       marker_line_color="white", marker_line_width=0.8, hoverinfo="skip")
    fig.update_geos(fitbounds="locations", visible=False)
    passos = []
    for a in anos:
        z, cd = estado(a)
        passos.append(dict(label=str(a), method="restyle", args=[{"z": [z], "customdata": [cd]}, [0]]))
    layout(fig, altura=560, margin=dict(l=0, r=0, t=10, b=60),
           sliders=[dict(active=anos.index(ano_inicial), steps=passos, x=0.05, len=0.9, y=0, pad=dict(t=5),
                         currentvalue=dict(prefix="ano: ", font=dict(size=14, color=TEXTO)),
                         font=dict(size=10, color=TEXTO_2))])
    # legenda 3 × 3
    x0, y0, lado = 0.76, 0.4, 0.05
    for c in range(3):
        for i in range(3):
            fig.add_shape(type="rect", xref="paper", yref="paper", x0=x0 + i * lado, x1=x0 + (i + 1) * lado,
                          y0=y0 + (2 - c) * lado * 1.6, y1=y0 + (3 - c) * lado * 1.6, fillcolor=BIVARIADA[c][i],
                          opacity=1, line=dict(color="white", width=1))
    for i, r in enumerate(inc_rot):
        fig.add_annotation(x=x0 + (i + 0.5) * lado, y=y0 - 0.01, xref="paper", yref="paper", text=r, showarrow=False,
                           yanchor="top", font=dict(size=10, color=TEXTO_2))
    for c, r in enumerate(cob_rot):
        fig.add_annotation(x=x0 + 3 * lado + 0.005, y=y0 + (2.5 - c) * lado * 1.6, xref="paper", yref="paper",
                           text=r, showarrow=False, xanchor="left", font=dict(size=10, color=TEXTO_2))
    fig.add_annotation(x=x0 + 1.5 * lado, y=y0 - 0.06, xref="paper", yref="paper", showarrow=False, yanchor="top",
                       text="incidência no ano<br>(casos por 100 mil)", font=dict(size=11, color=TEXTO_2))
    fig.add_annotation(x=x0 + 3 * lado + 0.005, y=y0 + 3 * lado * 1.6 + 0.04, xref="paper", yref="paper",
                       showarrow=False, xanchor="left", text="cobertura D1", font=dict(size=11, color=TEXTO_2))
    return fig


TETO = 150  # cobertura acima disso é cortada (municípios pequenos têm valores extremos)


# ---------------------------------------------------------------- PCA das trajetórias
def pca_trajetorias(anos=(2007, 2022)) -> tuple[go.Figure, np.ndarray]:
    """Cada município é a sua trajetória de cobertura D1 (um valor por ano); PCA (via SVD) projeta em 2D.

    Cor = incidência no surto (2018-2020). Devolve também a variância explicada pelos dois componentes."""
    m = dados_municipios()
    t = m[m["ano"].between(*anos)].pivot_table(index="codigo_municipio", columns="ano",
                                               values="cobertura_d1_percentual").dropna()
    x = t.clip(upper=TETO).to_numpy(dtype=float)
    xc = x - x.mean(axis=0)
    u, s, vt = np.linalg.svd(xc, full_matrices=False)
    pc = xc @ vt[:2].T
    var = (s ** 2 / (s ** 2).sum())[:2]
    # sinais: PC1 positivo = cobertura média mais alta
    if np.corrcoef(pc[:, 0], x.mean(axis=1))[0, 1] < 0:
        pc[:, 0] *= -1
    inc = (m[m["ano"].between(2018, 2020)].groupby("codigo_municipio")
           .agg(casos=("casos_confirmados", "sum"), pop=("populacao_total", "mean")))
    inc = (1e5 * inc["casos"] / inc["pop"]).reindex(t.index).fillna(0)
    info = m.drop_duplicates("codigo_municipio").set_index("codigo_municipio").reindex(t.index)
    ordem = np.argsort(inc.to_numpy())  # os com mais incidência por cima
    cores = np.array(cor_classe(inc.to_numpy(), INCIDENCIA))
    fig = go.Figure(go.Scattergl(
        x=pc[ordem, 0], y=pc[ordem, 1], mode="markers",
        marker=dict(size=5, color=cores[ordem], line=dict(color="rgba(0,0,0,0.25)", width=0.3)),
        customdata=np.c_[info["municipio"].fillna("-").to_numpy()[ordem], info["uf"].to_numpy()[ordem],
                         x.mean(axis=1)[ordem], inc.to_numpy()[ordem]],
        hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>D1 média 2007-2022: %{customdata[2]:.0f}%<br>"
                      "incidência 2018-2020: %{customdata[3]:.1f} por 100 mil<extra></extra>", showlegend=False))
    for k, (cor, rot) in enumerate(zip(INCIDENCIA["cores"], INCIDENCIA["rotulos"])):
        fig.add_scattergl(x=[None], y=[None], mode="markers", marker=dict(size=9, color=cor,
                          line=dict(color=GRADE, width=0.5)), name=rot, legendgroup="inc",
                          legendgrouptitle_text="incidência 2018-2020")
    fig.update_xaxes(title=f"componente 1 ({br(100 * var[0], 0)}% da variância): nível da cobertura",
                     zeroline=False, showgrid=False)
    fig.update_yaxes(title=f"componente 2 ({br(100 * var[1], 0)}%): antes × depois de 2015",
                     zeroline=False, showgrid=False)
    layout(fig, altura=540, margin=dict(l=10, r=10, t=10, b=10))
    return fig, vt[:2]
