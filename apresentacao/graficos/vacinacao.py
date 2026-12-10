"""Variação da vacinação entre dois anos, por UF (mapa + ranking), com seletor do par de anos.

Adaptado do mapa "2026 x 2025: onde a vacinação cresceu ou caiu" do Lucas (notebook 9, seção 6, arquivado):
aqui qualquer ano contra o anterior, nos mesmos meses (jan-set, os meses que 2026 tem), em doses por mil
habitantes para comparar UFs de tamanhos diferentes.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from tema import (GOLD, RAMPA_AZUL, RAMPA_LARANJA, TEXTO, TEXTO_2, barra_classes, br, classe, cor_classe,
                  escala_discreta, layout, malha_uf, ufs_meta)

MESES = range(1, 10)          # jan-set
ANOS = (2008, 2026)
VARIACAO = dict(limites=[-np.inf, -30, -10, 10, 30, np.inf],
                cores=[RAMPA_LARANJA[3], RAMPA_LARANJA[1], "#ecebe6", RAMPA_AZUL[1], RAMPA_AZUL[3]],
                rotulos=["queda > 30%", "queda 10-30%", "-10% a +10%", "alta 10-30%", "alta > 30%"])


def _doses_por_mil() -> pd.DataFrame:
    m = pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_mes.parquet")
    m = m[(m["nivel"] == "uf") & m["mes"].isin(MESES)]
    g = m.groupby(["ano", "codigo_uf"]).agg(doses=("doses_aplicadas", "sum"), pop=("populacao_total", "mean"))
    g["por_mil"] = 1e3 * g["doses"] / g["pop"]
    return g["por_mil"].unstack("codigo_uf")


def variacao_doses(ano_inicial=2026) -> go.Figure:
    t = _doses_por_mil()
    meta = ufs_meta().set_index("codigo_uf")
    geo = malha_uf()
    ids = [f["id"] for f in geo["features"]]
    anos = [a for a in range(ANOS[0], ANOS[1] + 1) if a in t.index and a - 1 in t.index]

    def estado(a):
        v = (100 * (t.loc[a] / t.loc[a - 1] - 1)).reindex(ids)
        ordem = v.sort_values()
        txt = [f"<b>{meta.loc[i, 'nome_uf']}</b><br>{a - 1}: {br(t.loc[a - 1, i])} doses por mil<br>"
               f"{a}: {br(t.loc[a, i])} doses por mil<br>variação: {br(v[i], 0)}%" for i in ids]
        mapa = go.Choropleth(geojson=geo, locations=ids, z=classe(v.to_numpy(), VARIACAO) + 0.5, zmin=0,
                             zmax=len(VARIACAO["cores"]), colorscale=escala_discreta(VARIACAO["cores"]),
                             text=txt, hovertemplate="%{text}<extra></extra>", marker_line_color="#c8c8c8",
                             marker_line_width=0.6,
                             colorbar=barra_classes(VARIACAO, "variação das doses por mil hab.", orientation="h",
                                                    x=0.27, xanchor="center", y=-0.02, yanchor="top", len=0.5,
                                                    thickness=12))
        barras = go.Bar(y=[meta.loc[i, "uf"] for i in ordem.index], x=ordem.values, orientation="h",
                        marker=dict(color=cor_classe(ordem.to_numpy(), VARIACAO)),
                        text=[f"{round(x):+d}%".replace("+", "") if round(x) <= 0 else f"+{round(x)}%" for x in ordem.values], textposition="outside",
                        cliponaxis=False,
                        textfont=dict(size=10, color=TEXTO_2),
                        hovertemplate="%{y}: %{x:.0f}%<extra></extra>", showlegend=False)
        return [mapa, barras]

    fig = make_subplots(rows=1, cols=2, column_widths=[0.56, 0.44], horizontal_spacing=0.12,
                        specs=[[{"type": "choropleth"}, {"type": "bar"}]])
    for tr, col in zip(estado(ano_inicial), (1, 2)):
        fig.add_trace(tr, row=1, col=col)
    fig.frames = [go.Frame(name=str(a), data=estado(a), traces=[0, 1]) for a in anos]
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_xaxes(ticksuffix="%", zeroline=True, zerolinecolor=TEXTO_2, showgrid=True, row=1, col=2)
    fig.update_yaxes(tickfont=dict(size=10), row=1, col=2)
    botoes = [dict(label=f"{a} × {a - 1}", method="animate",
                   args=[[str(a)], dict(mode="immediate", frame=dict(duration=0, redraw=True),
                                        transition=dict(duration=0))]) for a in reversed(anos)]
    layout(fig, altura=540, margin=dict(l=10, r=30, t=40, b=60),
           updatemenus=[dict(type="dropdown", buttons=botoes, x=0.0, y=1.08, xanchor="left", yanchor="top",
                             active=list(reversed(anos)).index(ano_inicial), font=dict(size=12))])
    fig.add_annotation(x=0.2, y=1.065, xref="paper", yref="paper", xanchor="left", showarrow=False,
                       text="anos comparados (mesmos meses: jan-set)", font=dict(size=12, color=TEXTO))
    return fig
