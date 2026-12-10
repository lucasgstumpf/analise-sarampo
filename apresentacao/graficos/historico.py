"""Panorama 2007-2026: cobertura por UF e mês, série nacional anual e as relações entre cobertura e casos.

Recriados a partir do notebook 12 (seções 0, 1, 4 e 7) em Plotly, com o tema comum.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from tema import (APAGADO, AZUL, COBERTURA, GOLD, INCIDENCIA, LARANJA, META, TEXTO_2, VIOLETA, barra_classes,
                  br, classe, cor_classe, escala_discreta, hover_comum, layout, malha_uf, rotulo_mes, titulos_paineis,
                  ufs_meta)

ANOS = (2007, 2026)


def _uf_ano() -> pd.DataFrame:
    return pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_ano.parquet")


# ---------------------------------------------------------------- cobertura por UF e mês
def cobertura_uf_mes() -> go.Figure:
    """Mapa de calor da cobertura D1 em 12 meses móveis: Brasil no topo e as UFs agrupadas por região."""
    m = pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_mes.parquet")
    meta = ufs_meta()
    t = m[m["nivel"] == "uf"].pivot_table(index="uf", columns="ano_mes", values="cobertura_d1_movel_12m")
    br_ = m[m["nivel"] == "brasil"].set_index("ano_mes")["cobertura_d1_movel_12m"]
    t = pd.concat([br_.rename("Brasil").to_frame().T, t.reindex(meta["uf"])])
    meses = list(t.columns)
    grupos = ["Brasil"] + meta["regiao"].tolist()
    nomes = ["Brasil"] + meta["uf"].tolist()
    z = classe(t.to_numpy(), COBERTURA) + 0.5
    datas = pd.to_datetime([mm + "-01" for mm in meses])
    texto = [[f"<b>{u}</b>, {rotulo_mes(mm)}<br>" + ("sem dado" if np.isnan(v) else f"{br(v)}%")
              for mm, v in zip(meses, linha)] for u, linha in zip(nomes, t.to_numpy())]
    fig = go.Figure(go.Heatmap(
        z=z, x=datas, y=[grupos, nomes], zmin=0, zmax=len(COBERTURA["cores"]),
        colorscale=escala_discreta(COBERTURA["cores"]), text=texto, hovertemplate="%{text}<extra></extra>",
        xgap=0, ygap=1, colorbar=barra_classes(COBERTURA, "cobertura D1<br>(meta 95%)")))
    fig.update_xaxes(dtick="M24", tickformat="%Y", showline=False, ticks="")
    fig.update_yaxes(autorange="reversed", showline=False, ticks="", tickfont=dict(size=10), showgrid=False,
                     showdividers=True, dividercolor="white", dividerwidth=3)
    layout(fig, altura=560, margin=dict(l=10, r=10, t=30, b=10))
    return fig


# ---------------------------------------------------------------- série nacional
def serie_nacional() -> go.Figure:
    """Três painéis com o mesmo eixo de anos: cobertura D1/D2, casos confirmados e % de UFs na meta."""
    u = _uf_ano()
    u = u[u["ano"].between(*ANOS)]
    d = u[u["nivel"] == "brasil"].sort_values("ano").set_index("ano")
    rot = {a: (f"{a}*" if p else str(a)) for a, p in d["ano_parcial"].items()}
    anos = list(d.index)

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.09, row_heights=[0.44, 0.3, 0.26],
                        subplot_titles=("Cobertura vacinal (%)", "Casos confirmados (escala log)",
                                        "UFs com cobertura D1 ≥ 95% (% das 27; número sobre a barra)"))
    for dose, cor, nome in [("d1", AZUL, "1ª dose (D1)"), ("d2", LARANJA, "2ª dose (D2)")]:
        fig.add_scatter(x=anos, y=d[f"cobertura_{dose}_percentual"], name=nome, mode="lines+markers",
                        line=dict(color=cor, width=2), marker=dict(size=7),
                        hovertemplate=f"{nome}: %{{y:.1f}}%<extra></extra>", row=1, col=1)
    fig.add_hline(y=META, line=dict(color=TEXTO_2, width=1, dash="dash"), row=1, col=1)
    fig.add_annotation(x=ANOS[1] + 0.4, y=META, text="meta 95%", showarrow=False, yshift=10, xanchor="right",
                       font=dict(size=12, color=TEXTO_2), row=1, col=1)
    fig.update_yaxes(range=[40, 120], ticksuffix="%", row=1, col=1)

    casos = d["casos_confirmados"].fillna(0).astype(int)
    fig.add_bar(x=anos, y=casos.clip(lower=1), marker_color=VIOLETA, name="casos confirmados", showlegend=False,
                customdata=casos.values, hovertemplate="casos: %{customdata:,}<extra></extra>", row=2, col=1)
    for a in casos[casos >= 800].index.tolist() + [ANOS[1]]:
        fig.add_annotation(x=a, y=np.log10(max(casos[a], 1)), text=br(casos[a], 0), showarrow=False, yshift=9,
                           font=dict(size=11, color=TEXTO_2), row=2, col=1)
    fig.update_yaxes(type="log", range=[-0.2, 4.9], tickvals=[1, 10, 100, 1000, 10000],
                     ticktext=["1", "10", "100", "1.000", "10.000"], row=2, col=1)

    ufs = u[u["nivel"] == "uf"]
    na_meta = ufs.groupby("ano")["cobertura_d1_percentual"].apply(lambda s: int((s >= META).sum())).reindex(anos)
    fig.add_bar(x=anos, y=100 * na_meta / 27, marker_color=AZUL, name="UFs na meta", showlegend=False,
                text=na_meta.values, textposition="outside", textfont=dict(size=11, color=TEXTO_2),
                customdata=na_meta.values, hovertemplate="UFs na meta: %{customdata} de 27<extra></extra>",
                cliponaxis=False, row=3, col=1)
    fig.update_yaxes(range=[0, 115], ticksuffix="%", tickvals=[0, 50, 100], row=3, col=1)

    fig.update_xaxes(tickvals=anos, ticktext=[rot[a] for a in anos], tickfont=dict(size=11), row=3, col=1)
    layout(fig, altura=520, legend=dict(orientation="h", x=1, xanchor="right", y=1.08, font=dict(size=12)),
           bargap=0.3, margin=dict(l=10, r=10, t=50, b=10))
    hover_comum(fig)
    titulos_paineis(fig, 3)
    return fig


# ---------------------------------------------------------------- linha do tempo com bolhas (Brasil)
PISO_INC = 0.0005  # anos sem casos desenhados no piso dos eixos log


def linha_do_tempo_nacional() -> go.Figure:
    """Eixo x = ano; linha = cobertura D1 do ano; em cada ano uma bolha com cor = incidência (classes) e
    área = casos confirmados. Lê-se da esquerda para a direita."""
    u = _uf_ano()
    d = u[(u["nivel"] == "brasil") & u["ano"].between(*ANOS)].sort_values("ano")
    anos = d["ano"].astype(int).tolist()
    rot = [f"{a}*" if p else str(a) for a, p in zip(anos, d["ano_parcial"])]
    cob = d["cobertura_d1_percentual"].to_numpy()
    casos = d["casos_confirmados"].fillna(0).astype(int).to_numpy()
    inc = d["incidencia_100mil"].fillna(0).to_numpy()
    fig = go.Figure()
    fig.add_scatter(x=anos, y=cob, mode="lines", line=dict(color=AZUL, width=2), name="cobertura D1",
                    hoverinfo="skip")
    fig.add_scatter(x=anos, y=cob, mode="markers", showlegend=False,
                    marker=dict(size=np.maximum(casos, 1), sizemode="area", sizeref=2 * casos.max() / 70 ** 2,
                                sizemin=7, color=cor_classe(inc, INCIDENCIA), line=dict(color=TEXTO_2, width=0.8)),
                    customdata=np.c_[rot, casos, inc],
                    hovertemplate="<b>%{customdata[0]}</b><br>D1: %{y:.1f}%<br>%{customdata[1]:,} casos "
                                  "(%{customdata[2]:.3f} por 100 mil)<extra></extra>")
    for k, (cor, r) in enumerate(zip(INCIDENCIA["cores"], INCIDENCIA["rotulos"])):
        fig.add_scatter(x=[None], y=[None], mode="markers", name=r, legendgroup="inc",
                        legendgrouptitle_text="incidência (por 100 mil)",
                        marker=dict(size=10, color=cor, line=dict(color=TEXTO_2, width=0.8)))
    fig.add_hline(y=META, line=dict(color=TEXTO_2, width=1, dash="dash"))
    fig.add_annotation(x=ANOS[0] - 0.4, y=META, text="meta 95%", showarrow=False, yshift=10, xanchor="left",
                       font=dict(size=12, color=TEXTO_2))
    fig.update_xaxes(tickvals=anos, ticktext=rot, tickfont=dict(size=11))
    fig.update_yaxes(range=[55, 125], ticksuffix="%", title="cobertura D1 no ano")
    fig.add_annotation(x=1, y=0, xref="paper", yref="paper", xanchor="right", yanchor="bottom", showarrow=False,
                       text="área da bolha = casos confirmados no ano", font=dict(size=11, color=APAGADO))
    layout(fig, altura=520, margin=dict(l=10, r=10, t=20, b=10))
    return fig


# ---------------------------------------------------------------- ondas do sarampo (1997-2026)
ANOS_ONDAS = [1997, 2014, 2018, 2019, 2020, 2021, 2025, 2026]


def ondas_sarampo(anos=ANOS_ONDAS) -> go.Figure:
    """Pequenos múltiplos: incidência anual por UF nos anos com mais casos ou mais recentes, desde 1997.

    Adaptado da "Matriz 1" do Breno (notebook 11, seção 2, arquivado), nas classes de incidência do tema.
    Casos: série anual por UF (tabela oficial do MS até 2006, SINAN depois); população: IBGE/DATASUS."""
    s = pd.read_parquet(GOLD / "sinan" / "gold_serie_casos_obitos_uf_ano.parquet")
    s = s[s["nivel"] == "uf"].rename(columns={"codigo": "uf"})
    p = pd.read_parquet(GOLD / "demografia" / "gold_populacao_uf_ano.parquet")
    meta = ufs_meta()
    geo = malha_uf()
    ids = [f["id"] for f in geo["features"]]
    sigla = dict(zip(meta["codigo_uf"], meta["uf"]))
    nome = dict(zip(meta["codigo_uf"], meta["nome_uf"]))
    ncol = 4
    nlin = int(np.ceil(len(anos) / ncol))
    br_ano = s.groupby("ano")["casos_confirmados"].sum()
    fig = make_subplots(rows=nlin, cols=ncol, specs=[[{"type": "choropleth"}] * ncol] * nlin,
                        horizontal_spacing=0.01, vertical_spacing=0.06,
                        subplot_titles=[f"{a}: {br(br_ano.get(a, 0), 0)} casos" for a in anos])
    for k, a in enumerate(anos):
        pop = p[p["ano"] == min(a, p["ano"].max())].set_index("codigo_uf")["populacao_total"]
        casos = s[s["ano"] == a].set_index("uf")["casos_confirmados"]
        c = np.array([casos.get(sigla[i], 0) for i in ids], dtype=float)
        inc = 1e5 * c / np.array([pop.get(i, np.nan) for i in ids], dtype=float)
        txt = [f"<b>{nome[i]}</b>, {a}<br>{int(n):,} casos<br>{br(v, 2)} por 100 mil" for i, n, v in zip(ids, c, inc)]
        fig.add_trace(go.Choropleth(
            geojson=geo, locations=ids, z=classe(inc, INCIDENCIA) + 0.5, zmin=0, zmax=len(INCIDENCIA["cores"]),
            colorscale=escala_discreta(INCIDENCIA["cores"]), text=txt, hovertemplate="%{text}<extra></extra>",
            marker_line_color="white", marker_line_width=0.4, showscale=k == 0,
            colorbar=barra_classes(INCIDENCIA, "casos por<br>100 mil hab.", len=0.7)), row=k // ncol + 1, col=k % ncol + 1)
    fig.update_geos(fitbounds="locations", visible=False)
    layout(fig, altura=540, margin=dict(l=0, r=0, t=30, b=0))
    for a in fig.layout.annotations[:len(anos)]:
        a.update(font=dict(size=13, color=TEXTO_2))
    return fig
