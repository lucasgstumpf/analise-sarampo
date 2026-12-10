"""Panorama espaço-temporal: cartograma hexagonal das UFs, com a série 2007-2026 de cada UF dentro do hexágono.

Posições dos hexágonos: as do cartograma hexagonal do Breno (notebook 10, arquivado; HEX_COORDS em
notebooks/archive/_gerar_notebook_small_multiples.py). Dentro de cada hexágono: a cobertura D1 anual (linha
azul, com a meta tracejada) e uma faixa com a incidência de cada ano, nas mesmas classes de cor do mapa.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from tema import APAGADO, AZUL, GOLD, GRADE, INCIDENCIA, META, TEXTO, TEXTO_2, br, cor_classe, layout

ANOS = (2007, 2026)
# Cartograma hexagonal do Breno: (coluna, linha) de cada UF
HEX_COORDS = {
    "RR": (2, 7), "AP": (6, 7),
    "AM": (1, 6), "PA": (4, 6), "TO": (5, 5), "RO": (2, 5), "AC": (0, 5),
    "MA": (6, 6), "PI": (6, 5), "CE": (7, 6), "RN": (8, 6), "PB": (8, 5), "PE": (8, 4), "AL": (8, 3), "SE": (7, 3),
    "BA": (6, 4),
    "MT": (3, 5), "GO": (4, 4), "DF": (5, 4), "MS": (3, 3),
    "MG": (5, 3), "ES": (6, 3), "RJ": (5, 2), "SP": (4, 2),
    "PR": (4, 1), "SC": (4, 0), "RS": (4, -1),
}
NCOL, NLIN, LIN0 = 9, 9, -1
LARGURA, ALTURA = 1150, 560
MARGEM = dict(l=10, r=10, t=10, b=10)
AREA_X = (0.0, 0.74)          # parte da figura ocupada pelo cartograma (o resto é a legenda)
Y_MIN, Y_MAX, FAIXA = 30, 125, 14   # eixo da cobertura; a faixa de incidência ocupa [Y_MIN, Y_MIN + FAIXA]


def _geometria():
    """Centro (em coordenadas de papel) e raio (em px) de cada hexágono."""
    w = LARGURA - MARGEM["l"] - MARGEM["r"]
    h = ALTURA - MARGEM["t"] - MARGEM["b"]
    passo_x = (AREA_X[1] - AREA_X[0]) * w / NCOL
    passo_y = h / NLIN
    raio = min(passo_x / 2, passo_y / np.sqrt(3)) * 0.98   # hexágono de topo plano
    centros = {uf: (AREA_X[0] + (c + 0.5) * passo_x / w, (l - LIN0 + 0.5) * passo_y / h)
               for uf, (c, l) in HEX_COORDS.items()}
    return centros, raio, w, h


def _caminho_hexagono(cx, cy, raio, w, h):
    pts = [(cx + raio * np.cos(a) / w, cy + raio * np.sin(a) / h) for a in np.radians(np.arange(0, 360, 60))]
    return "M " + " L ".join(f"{x:.5f},{y:.5f}" for x, y in pts) + " Z"


def grade_uf() -> go.Figure:
    u = pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_ano.parquet")
    d = u[(u["nivel"] == "uf") & u["ano"].between(*ANOS)]
    anos = list(range(ANOS[0], ANOS[1] + 1))
    centros, raio, w, h = _geometria()
    # retângulo do minigráfico inscrito no hexágono (deixa espaço para a sigla em cima)
    meia_l, meia_a = 0.8 * raio / w, 0.55 * raio / h
    fig = go.Figure()
    eixos = {}
    for k, (uf, (cx, cy)) in enumerate(centros.items(), start=1):
        sx = "" if k == 1 else str(k)
        eixos[f"xaxis{sx}"] = dict(domain=[cx - meia_l, cx + meia_l], anchor=f"y{sx}", visible=False,
                                   range=[ANOS[0] - 0.5, ANOS[1] + 0.5])
        eixos[f"yaxis{sx}"] = dict(domain=[cy - meia_a - 0.15 * raio / h, cy + meia_a - 0.15 * raio / h],
                                   anchor=f"x{sx}", visible=False, range=[Y_MIN, Y_MAX])
        g = d[d["uf"] == uf].set_index("ano").reindex(anos)
        inc = g["incidencia_100mil"].fillna(0).to_numpy()
        casos = g["casos_confirmados"].fillna(0).astype(int).to_numpy()
        cob = g["cobertura_d1_percentual"].to_numpy()
        hover = [f"<b>{uf}</b>, {a}<br>D1: {'-' if np.isnan(v) else br(v) + '%'}<br>{casos[i]:,} casos "
                 f"({br(inc[i], 2)} por 100 mil)" for i, (a, v) in enumerate(zip(anos, cob))]
        fig.add_bar(x=anos, y=[FAIXA] * len(anos), base=Y_MIN, width=1, xaxis=f"x{sx}", yaxis=f"y{sx}",
                    marker=dict(color=cor_classe(inc, INCIDENCIA), line=dict(width=0)), hovertext=hover,
                    hovertemplate="%{hovertext}<extra></extra>", showlegend=False)
        fig.add_scatter(x=anos, y=np.clip(cob, Y_MIN + FAIXA, Y_MAX), mode="lines", xaxis=f"x{sx}", yaxis=f"y{sx}",
                        line=dict(color=AZUL, width=1.4), hovertext=hover,
                        hovertemplate="%{hovertext}<extra></extra>", showlegend=False)
        fig.add_scatter(x=[anos[0], anos[-1]], y=[META, META], mode="lines", xaxis=f"x{sx}", yaxis=f"y{sx}",
                        line=dict(color=TEXTO_2, width=0.8, dash="dash"), hoverinfo="skip", showlegend=False)
        fig.add_shape(type="path", xref="paper", yref="paper", path=_caminho_hexagono(cx, cy, raio, w, h),
                      fillcolor="rgba(0,0,0,0)", opacity=1, line=dict(color=GRADE, width=1.2), layer="below")
        fig.add_annotation(x=cx, y=cy + 0.62 * raio / h, xref="paper", yref="paper", text=f"<b>{uf}</b>",
                           showarrow=False, font=dict(size=10, color=TEXTO))
    fig.update_layout(**eixos)

    # Legenda (à direita do cartograma): uma linha por classe, quadrado + rótulo
    x0, y_topo, passo = 0.79, 0.78, 0.045
    fig.add_annotation(x=x0, y=y_topo + 0.07, xref="paper", yref="paper", xanchor="left", yanchor="middle",
                       showarrow=False, text="faixa: incidência no ano<br>(casos por 100 mil hab.)", align="left",
                       font=dict(size=11, color=TEXTO_2))
    for k, (cor, rot) in enumerate(zip(INCIDENCIA["cores"], INCIDENCIA["rotulos"])):
        y = y_topo - k * passo
        fig.add_shape(type="rect", xref="paper", yref="paper", x0=x0, x1=x0 + 0.02, y0=y - 0.014, y1=y + 0.014,
                      fillcolor=cor, opacity=1, line=dict(color=GRADE, width=0.5))
        fig.add_annotation(x=x0 + 0.027, y=y, xref="paper", yref="paper", xanchor="left", yanchor="middle",
                           showarrow=False, text=rot, font=dict(size=11, color=TEXTO_2))
    y = y_topo - len(INCIDENCIA["cores"]) * passo - 0.03
    fig.add_shape(type="line", xref="paper", yref="paper", x0=x0, x1=x0 + 0.02, y0=y, y1=y,
                  line=dict(color=AZUL, width=2), opacity=1)
    fig.add_annotation(x=x0 + 0.027, y=y, xref="paper", yref="paper", xanchor="left", yanchor="middle",
                       showarrow=False, text="cobertura D1 no ano<br>(tracejado: meta 95%)", align="left",
                       font=dict(size=11, color=TEXTO_2))
    fig.add_annotation(x=x0, y=y - 0.09, xref="paper", yref="paper", xanchor="left", yanchor="middle",
                       showarrow=False, text="cada hexágono: 2007 a 2026", font=dict(size=11, color=APAGADO))
    layout(fig, altura=ALTURA, largura=LARGURA, bargap=0, margin=MARGEM)
    return fig
