"""Perfis das UFs: coordenadas paralelas com destaque (uma linha por UF, poucos eixos, rótulos e hover)."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from tema import (APAGADO, GOLD, REGIOES, SEM_DADO, TEXTO, TEXTO_2, VIOLETA, br, layout, ufs_meta)

N_DESTAQUE = 6  # UFs destacadas por padrão: as de maior incidência no surto


def _indicadores() -> pd.DataFrame:
    u = pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_ano.parquet")
    u = u[u["nivel"] == "uf"]
    media = lambda a0, a1, col: u[u["ano"].between(a0, a1)].groupby("uf")[col].mean()
    soma = lambda a0, a1, col: u[u["ano"].between(a0, a1)].groupby("uf")[col].sum()
    pop = u[u["ano"].between(2018, 2020)].groupby("uf")["populacao_total"].mean()
    social = pd.read_parquet(GOLD / "integrada" / "gold_perfil_social_uf.parquet").set_index("uf")
    return pd.DataFrame({
        "cob_antes": media(2015, 2017, "cobertura_d1_percentual"),
        "inc_surto": 1e5 * soma(2018, 2020, "casos_confirmados") / pop,
        "cob_pandemia": media(2020, 2022, "cobertura_d1_percentual"),
        "abandono": media(2020, 2022, "abandono_percentual"),
        "renda": social["renda_per_capita_reais"],
    }).dropna()


# (coluna, rótulo, formato, escala log?)
EIXOS = [("cob_antes", "cobertura D1<br>2015-2017", (0, "%"), False),
         ("inc_surto", "incidência<br>2018-2020 (log)", (1, ""), True),
         ("cob_pandemia", "cobertura D1<br>2020-2022", (0, "%"), False),
         ("abandono", "abandono D1→D2<br>2020-2022", (0, "%"), False),
         ("renda", "renda per capita<br>2024 (R$)", (0, ""), False)]


def _fmt(v, f):
    casas, sufixo = f
    return br(v, casas) + sufixo


def coordenadas_paralelas() -> go.Figure:
    d = _indicadores()
    meta = ufs_meta().set_index("uf")
    norm = pd.DataFrame(index=d.index)
    limites = {}
    for col, _, _, log in EIXOS:
        v = np.log10(d[col].clip(lower=0.05)) if log else d[col]
        lo, hi = v.min(), v.max()
        limites[col] = (lo, hi)
        norm[col] = (v - lo) / (hi - lo)
    x = list(range(len(EIXOS)))
    destaque = d["inc_surto"].nlargest(N_DESTAQUE).index.tolist()
    ordem = [u for u in d.index if u not in destaque] + destaque  # destacadas por cima

    fig = go.Figure()
    for u in ordem:
        hover = "<br>".join(f"{r.replace('<br>', ' ')}: {_fmt(d.loc[u, c], f)}" for c, r, f, _ in EIXOS)
        fig.add_scatter(x=x, y=norm.loc[u].to_numpy(), mode="lines+markers", name=u,
                        line=dict(color=VIOLETA if u in destaque else SEM_DADO, width=2.5 if u in destaque else 1.2),
                        marker=dict(size=5), showlegend=False,
                        hovertemplate=f"<b>{meta.loc[u, 'nome_uf']}</b> ({meta.loc[u, 'regiao']})<br>{hover}<extra></extra>")
    # rótulo das UFs no último eixo (só as destacadas, para não poluir)
    ultimo = norm.loc[destaque].iloc[:, -1].sort_values()
    anterior = -1.0
    for u, y in ultimo.items():  # rótulos que ficariam colados sobem um pouco
        y_rot = max(y, anterior + 0.045)
        anterior = y_rot
        fig.add_annotation(x=x[-1], y=y_rot, text=u, showarrow=False, xanchor="left", xshift=6,
                           font=dict(size=11, color=TEXTO))
    # eixos verticais com mínimo e máximo
    for k, (col, rot, f, log) in enumerate(EIXOS):
        fig.add_vline(x=k, line=dict(color=TEXTO_2, width=1))
        lo, hi = limites[col]
        txt = lambda v: _fmt(10 ** v if log else v, f)
        fig.add_annotation(x=k, y=1.0, text=txt(hi), showarrow=False, yshift=10, font=dict(size=10, color=APAGADO))
        fig.add_annotation(x=k, y=0.0, text=txt(lo), showarrow=False, yshift=-10, font=dict(size=10, color=APAGADO))
        fig.add_annotation(x=k, y=1.12, text=rot, showarrow=False, font=dict(size=12, color=TEXTO))
    # botões para trocar o destaque (UFs do surto ou uma região)
    grupos = [("maior incidência no surto", destaque)] + [
        (r, [u for u in d.index if meta.loc[u, "regiao"] == r]) for r in REGIOES]
    botoes = []
    for nome, ufs in grupos:
        cores = [VIOLETA if u in ufs else SEM_DADO for u in ordem]
        larg = [2.5 if u in ufs else 1.2 for u in ordem]
        botoes.append(dict(label=nome, method="restyle",
                           args=[{"line.color": cores, "line.width": larg, "marker.color": cores}]))
    # menu no topo, abrindo para baixo sobre o gráfico: embaixo, as opções saíam da área da figura e não
    # dava para clicar nelas
    fig.update_layout(updatemenus=[dict(type="dropdown", direction="down", x=0.0, xanchor="left", y=1.12,
                                        yanchor="top", buttons=botoes, active=0, showactive=True,
                                        font=dict(size=11), bgcolor="white")])
    fig.add_annotation(x=0.2, y=1.1, xref="paper", yref="paper", xanchor="left", showarrow=False,
                       text="destaque", font=dict(size=11, color=TEXTO_2))
    fig.update_xaxes(visible=False, range=[-0.3, len(EIXOS) - 0.55])
    fig.update_yaxes(visible=False, range=[-0.12, 1.22])
    layout(fig, altura=540, margin=dict(l=10, r=10, t=60, b=10))
    return fig
