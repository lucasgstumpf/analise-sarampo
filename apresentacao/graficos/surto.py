"""O surto de 2018-2020: linha do tempo dos casos por UF.

Recriado a partir do notebook 12 (seção 6) em Plotly, com o tema comum.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from tema import (GRADE, RAMPA_VIOLETA, TEXTO_2, VIOLETA, br, casos_uf_mes, layout, rotulo_mes)

PERIODO = ("2018-01", "2022-12")


def linha_do_tempo_uf(periodo=PERIODO, chegada=5) -> go.Figure:
    """Uma linha por UF, do primeiro ao último mês com casos; bolhas = casos no mês (área), pico em destaque.

    UFs na ordem do mês em que acumularam `chegada` casos (as que nunca chegam vão para o fim)."""
    m = casos_uf_mes()  # mês de notificação, padrão da apresentação
    m = m[m["ano_mes"].between(*periodo)]
    casos = m.pivot_table(index="uf", columns="ano_mes", values="casos_confirmados").fillna(0)
    meses = list(casos.columns)
    acumulado = casos.cumsum(axis=1)
    total = casos.sum(axis=1)
    chegou = (acumulado >= chegada).idxmax(axis=1).where(total >= chegada)
    primeiro = (casos > 0).idxmax(axis=1).where(total > 0)
    ufs = [u for u in casos.index if total[u] > 0]
    ordem = sorted(ufs, key=lambda u: (pd.isna(chegou[u]), chegou[u] if pd.notna(chegou[u]) else primeiro[u], u))
    data = {mm: pd.Timestamp(mm + "-15") for mm in meses}
    rotulo = {u: f"{u} ({br(total[u], 0)})" for u in ordem}

    fig = go.Figure()
    xs, ys, tam, txt = [], [], [], []
    picos_x, picos_y, picos_t = [], [], []
    for u in ordem:
        ativos = [mm for mm in meses if casos.loc[u, mm] > 0]
        fig.add_scatter(x=[data[ativos[0]], data[ativos[-1]]], y=[rotulo[u]] * 2, mode="lines",
                        line=dict(color=GRADE, width=2), hoverinfo="skip", showlegend=False)
        for mm in ativos:
            n = int(casos.loc[u, mm])
            xs.append(data[mm]); ys.append(rotulo[u]); tam.append(n)
            txt.append(f"<b>{u}</b>, {rotulo_mes(mm)}: {br(n, 0)} casos")
        pico = casos.loc[u].idxmax()
        picos_x.append(data[pico]); picos_y.append(rotulo[u])
        picos_t.append(f"<b>{u}</b>: pico em {rotulo_mes(pico)} ({br(casos.loc[u, pico], 0)} casos)<br>"
                       f"primeiro caso: {rotulo_mes(ativos[0])}; último: {rotulo_mes(ativos[-1])}<br>"
                       f"total no período: {br(total[u], 0)}")
    tam = np.asarray(tam, dtype=float)
    fig.add_scatter(x=xs, y=ys, mode="markers", text=txt, hovertemplate="%{text}<extra></extra>", showlegend=False,
                    marker=dict(size=tam, sizemode="area", sizeref=2 * tam.max() / 34 ** 2, sizemin=3,
                                color=RAMPA_VIOLETA[2], opacity=0.85, line=dict(color="white", width=0.5)))
    fig.add_scatter(x=picos_x, y=picos_y, mode="markers", text=picos_t, hovertemplate="%{text}<extra></extra>",
                    showlegend=False, marker=dict(symbol="line-ns", size=14, line=dict(color=VIOLETA, width=2.5)))
    for ano in range(int(periodo[0][:4]) + 1, int(periodo[1][:4]) + 1):
        fig.add_vline(x=pd.Timestamp(f"{ano}-01-01"), line=dict(color=GRADE, width=1))
    fig.update_yaxes(autorange="reversed", showline=False, ticks="", tickfont=dict(size=11), showgrid=False,
                     categoryorder="array", categoryarray=[rotulo[u] for u in ordem],
                     title=dict(text=f"UFs na ordem em que acumularam {chegada} casos", font=dict(size=12, color=TEXTO_2)))
    jan_jul = [mm for mm in meses if mm[5:] in ("01", "07")]
    fig.update_xaxes(tickvals=[pd.Timestamp(mm + "-01") for mm in jan_jul],
                     ticktext=[rotulo_mes(mm) for mm in jan_jul], showgrid=False, tickfont=dict(size=11))
    layout(fig, altura=540, margin=dict(l=10, r=10, t=10, b=10))
    return fig

