"""2025 e 2026: cada caso no mapa (com recorte de tempo) e os focos recentes em pequenos múltiplos.

Substituem as seções 9 e 10 do notebook 12 (casos por idade e capital paulista).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from IPython.display import HTML, display
from plotly.subplots import make_subplots

from tema import (AZUL, GOLD, META, RAMPA_AZUL, SEM_DADO, TEXTO, TEXTO_2, VACINAL, VIOLETA, br,
                  centroides_municipios, layout, malha_uf, mostrar, rotulo_mes, ufs_meta)

ANOS = (2025, 2026)


def casos_recentes() -> pd.DataFrame:
    """Casos confirmados de 2025-2026, um por linha, com município (residência, senão notificação)."""
    g = pd.read_parquet(GOLD / "sinan" / "gold_sinan_notificacoes.parquet")
    c = g[(g["classificacao_final"] == 1) & g["ano_notificacao"].isin(ANOS)].copy()
    c["codigo_municipio"] = c["municipio_residencia"].fillna(c["municipio_notificacao"]).astype("string")
    c["codigo_uf"] = c["uf_residencia"].fillna(c["uf_notificacao"]).astype("string")
    c["vacinal"] = c["historico_vacinal"].map({1: "vacinado", 2: "não vacinado", 9: "ignorado"}).fillna("ignorado")
    c["ano_mes"] = c["data_notificacao"].dt.strftime("%Y-%m")
    return c


# ---------------------------------------------------------------- glifos dos casos
# Forma = faixa etária; preenchimento = histórico vacinal; contorno escuro grosso = hospitalizado;
# ponto central ("-dot") = caso não autóctone do município de residência (TPAUTOCTO = 2; não quer dizer
# importado do exterior, que depende do país provável de infecção, ainda fora da gold).
FORMA_IDADE = {"< 1 ano": "circle", "1-4": "square", "5-14": "diamond", "15-39": "triangle-up", "40+": "star"}
RACA = {1: "branca", 2: "preta", 3: "amarela", 4: "parda", 5: "indígena"}


def _atributos(c: pd.DataFrame) -> pd.DataFrame:
    c = c.copy()
    c["faixa"] = pd.cut(c["idade_anos"], [-0.1, 0.999, 4.999, 14.999, 39.999, 200], labels=list(FORMA_IDADE))
    c["raca"] = c["raca_cor"].map(RACA).fillna("ignorada")
    c["hosp"] = c["hospitalizado"].eq(1).fillna(False).astype(bool)
    c["importado"] = c["caso_autoctone"].eq(2).fillna(False).astype(bool)
    c["origem"] = c["caso_autoctone"].map({1: "autóctone do município", 2: "não autóctone do município"}).fillna("indeterminado")
    c["sexo_txt"] = c["sexo"].map({"M": "masculino", "F": "feminino"}).fillna("ignorado")
    return c


def mapa_casos(recorte_inicial=("2025-01", "2026-09")):
    """Um glifo por caso no centroide do município (com pequeno deslocamento).

    A barra abaixo do mapa recorta o período (início e fim): mapa_casos.js apaga os glifos fora dele."""
    c = _atributos(casos_recentes()).merge(centroides_municipios(), on="codigo_municipio", how="left")
    nomes = pd.read_csv(GOLD / "vacinacao" / "dim_municipios.csv", dtype=str)
    c["municipio"] = c["codigo_municipio"].map(dict(zip(nomes.iloc[:, 0], nomes.iloc[:, 1].str.title())))
    rng = np.random.default_rng(7)  # deslocamento fixo, para os glifos do mesmo município não se sobreporem
    raio = 0.15 * np.sqrt(c.groupby("codigo_municipio")["codigo_municipio"].transform("size"))
    ang = rng.uniform(0, 2 * np.pi, len(c))
    dist = raio * np.sqrt(rng.uniform(0, 1, len(c)))
    c["lon_p"] = c["lon"] + dist * np.cos(ang)
    c["lat_p"] = c["lat"] + dist * np.sin(ang)
    meses = [f"{a}-{m:02d}" for a in ANOS for m in range(1, 13) if f"{a}-{m:02d}" <= c["ano_mes"].max()]

    geo = malha_uf()
    ids = [f["id"] for f in geo["features"]]
    fig = go.Figure(go.Choropleth(geojson=geo, locations=ids, z=[0] * len(ids), colorscale=[[0, "#f7f7f5"],
                                  [1, "#f7f7f5"]], showscale=False, marker_line_color="#c8c8c8",
                                  marker_line_width=0.6, hoverinfo="skip"))
    pontos = {}
    for k, cor in VACINAL.items():
        g = c[c["vacinal"] == k]
        pontos[k] = g["ano_mes"].map({m: i for i, m in enumerate(meses)}).tolist()
        simbolos = [FORMA_IDADE.get(f, "circle") + ("-dot" if imp else "") for f, imp in zip(g["faixa"], g["importado"])]
        fig.add_scattergeo(
            lon=g["lon_p"], lat=g["lat_p"], mode="markers", name=k, showlegend=False,
            marker=dict(size=11, color=cor, symbol=simbolos,
                        line=dict(color=[TEXTO if h else "white" for h in g["hosp"]],
                                  width=[2.2 if h else 0.8 for h in g["hosp"]])),
            # hover sem data exata, idade exata, sexo ou raça/cor: com o município, esses dados poderiam
            # identificar pessoas em municípios pequenos
            customdata=np.c_[g["municipio"].fillna("-"), g["ano_mes"].map(rotulo_mes), g["faixa"].astype(str),
                             np.where(g["hosp"], "sim", "não"), g["origem"]],
            hovertemplate="<b>%{customdata[0]}</b><br>notificação: %{customdata[1]}<br>idade: %{customdata[2]}<br>"
                          f"hospitalizado: %{{customdata[3]}}<br>%{{customdata[4]}}; {k}<extra></extra>")
    # legenda (traços só de legenda, depois dos três traços de casos, que o mapa_casos.js recorta)
    for k, cor in VACINAL.items():
        fig.add_scattergeo(lon=[None], lat=[None], mode="markers", name=k, legendgroup="vac",
                           legendgrouptitle_text="preenchimento: histórico vacinal",
                           marker=dict(size=10, color=cor, line=dict(color="white", width=0.8)))
    for f, simb in FORMA_IDADE.items():
        fig.add_scattergeo(lon=[None], lat=[None], mode="markers", name=f, legendgroup="idade",
                           legendgrouptitle_text="forma: idade", marker=dict(size=10, symbol=simb, color=SEM_DADO,
                                                                              line=dict(color=TEXTO_2, width=0.8)))
    fig.add_scattergeo(lon=[None], lat=[None], mode="markers", name="hospitalizado", legendgroup="marcas",
                       legendgrouptitle_text="marcas", marker=dict(size=10, color=SEM_DADO, line=dict(color=TEXTO, width=2.2)))
    fig.add_scattergeo(lon=[None], lat=[None], mode="markers", name="não autóctone do município", legendgroup="marcas",
                       marker=dict(size=10, color=SEM_DADO, symbol="circle-dot", line=dict(color=TEXTO_2, width=0.8)))
    fig.update_geos(fitbounds="locations", visible=False)
    layout(fig, altura=470, margin=dict(l=0, r=0, t=10, b=0),
           legend=dict(x=0.8, y=0.98, xanchor="left", yanchor="top", font=dict(size=11), tracegroupgap=6))
    mostrar(fig)

    dados = dict(meses=meses, rotulos=[rotulo_mes(m) for m in meses], pontos=[pontos[k] for k in VACINAL],
                 recorte=[meses.index(recorte_inicial[0]), meses.index(min(recorte_inicial[1], meses[-1]))])
    script = Path(__file__).with_name("mapa_casos.js").read_text(encoding="utf-8")
    display(HTML('<div class="mapa-casos"></div><script>'
                 + script.replace("__DADOS__", json.dumps(dados, separators=(",", ":"))) + "</script>"))


# ---------------------------------------------------------------- ícones por raça/cor e idade
def icones_casos() -> go.Figure:
    """Gráfico de ícones (isotipo): um quadrado por caso, em linhas de raça/cor e colunas de faixa etária;
    cor = histórico vacinal. Contagens exatas, sem escala a ler."""
    c = _atributos(casos_recentes())
    linhas = [r for r in ["branca", "parda", "preta", "amarela", "indígena", "ignorada"] if (c["raca"] == r).any()]
    colunas = list(FORMA_IDADE)
    por_linha = 8  # ícones por linha dentro de cada célula
    xs, ys, cores, textos = [], [], [], []
    ordem_vac = {k: i for i, k in enumerate(VACINAL)}
    for li, r in enumerate(linhas):
        for ci, f in enumerate(colunas):
            g = c[(c["raca"] == r) & (c["faixa"] == f)].copy()
            g = g.sort_values("vacinal", key=lambda s: s.map(ordem_vac))
            for k, (_, caso) in enumerate(g.iterrows()):
                xs.append(ci * (por_linha + 2) + k % por_linha)
                ys.append(-(li * 5 + k // por_linha))
                cores.append(VACINAL[caso["vacinal"]])
                textos.append(f"{r}, {f}: {caso['vacinal']}")
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="markers", text=textos, hovertemplate="%{text}<extra></extra>",
                               marker=dict(symbol="square", size=13, color=cores, line=dict(color="white", width=1)),
                               showlegend=False))
    for k, cor in VACINAL.items():
        fig.add_scatter(x=[None], y=[None], mode="markers", name=k, marker=dict(symbol="square", size=12, color=cor))
    contagem = c.groupby(["raca", "faixa"], observed=False).size()
    fig.update_xaxes(tickvals=[ci * (por_linha + 2) + (por_linha - 1) / 2 for ci in range(len(colunas))],
                     ticktext=[f"{f}<br>({int(contagem.xs(f, level='faixa').sum())})" for f in colunas],
                     side="top", showline=False, ticks="", showgrid=False, zeroline=False)
    fig.update_yaxes(tickvals=[-(li * 5) - 0.5 for li in range(len(linhas))],
                     ticktext=[f"{r} ({int(contagem.xs(r, level='raca').sum())})" for r in linhas],
                     showline=False, ticks="", showgrid=False, zeroline=False)
    layout(fig, altura=480, margin=dict(l=10, r=10, t=40, b=10),
           legend=dict(orientation="h", x=1, xanchor="right", y=-0.05, title="histórico vacinal: "))
    return fig


# ---------------------------------------------------------------- focos recentes
def focos_recentes(minimo=5) -> go.Figure:
    """Pequenos múltiplos, um por UF com pelo menos `minimo` casos em 2025-2026:
    casos por semana (cima) e cobertura D1 dos municípios com casos × UF (baixo, base nominal)."""
    c = casos_recentes()
    meta = ufs_meta().set_index("codigo_uf")
    tot = c.groupby("codigo_uf").size()
    focos = tot[tot >= minimo].sort_values(ascending=False).index.tolist()
    nom = pd.read_parquet(GOLD / "demografia" / "gold_cobertura_nominal_municipio_ano.parquet")
    nom_uf = pd.read_parquet(GOLD / "demografia" / "gold_cobertura_nominal_uf_ano.parquet")
    anos_cob = list(range(2020, 2027))

    fig = make_subplots(rows=2, cols=len(focos), shared_xaxes=False, vertical_spacing=0.2, horizontal_spacing=0.06,
                        row_heights=[0.55, 0.45],
                        subplot_titles=[f"{meta.loc[u, 'nome_uf']}: {tot[u]} casos" for u in focos]
                        + ["cobertura D1 (%)"] * len(focos))
    for j, u in enumerate(focos, start=1):
        g = c[c["codigo_uf"] == u]
        semana = (g["data_notificacao"] - pd.to_timedelta((g["data_notificacao"].dt.dayofweek + 1) % 7, unit="D"))
        s = semana.dt.normalize().value_counts().sort_index()
        fig.add_bar(x=s.index, y=s.values, marker_color=VIOLETA, showlegend=False, width=6 * 86400000,
                    hovertemplate="semana de %{x|%d/%m/%Y}: %{y} casos<extra></extra>", row=1, col=j)
        fig.update_xaxes(range=[pd.Timestamp("2025-01-01"), pd.Timestamp("2026-10-01")], dtick="M6",
                         tickformat="%m/%Y", tickfont=dict(size=10), row=1, col=j)
        fig.update_yaxes(tickformat="d", rangemode="tozero", row=1, col=j)
        mun = g["codigo_municipio"].unique()
        m = nom[nom["codigo_municipio"].isin(mun)].groupby("ano")[["doses_d1", "populacao_alvo"]].sum()
        cob_mun = (100 * m["doses_d1"] / m["populacao_alvo"]).reindex(anos_cob)
        cob_uf = nom_uf[nom_uf["codigo_uf"] == u].set_index("ano")["cobertura_d1_percentual"].reindex(anos_cob)
        fig.add_scatter(x=anos_cob, y=cob_uf, mode="lines", line=dict(color=RAMPA_AZUL[1], width=2), name="UF",
                        legendgroup="uf", showlegend=j == 1, hovertemplate="UF, %{x}: %{y:.1f}%<extra></extra>",
                        row=2, col=j)
        fig.add_scatter(x=anos_cob, y=cob_mun, mode="lines+markers", line=dict(color=AZUL, width=2),
                        marker=dict(size=5), name="municípios com casos", legendgroup="mun", showlegend=j == 1,
                        hovertemplate=f"{len(mun)} município(s) com casos, %{{x}}: %{{y:.1f}}%<extra></extra>",
                        row=2, col=j)
        fig.add_hline(y=META, line=dict(color=TEXTO_2, width=1, dash="dash"), row=2, col=j)
        fig.update_yaxes(range=[40, 125], ticksuffix="%", row=2, col=j)
        fig.update_xaxes(dtick=2, tickfont=dict(size=10), row=2, col=j)
    layout(fig, altura=540, legend=dict(orientation="h", x=1, xanchor="right", y=-0.08),
           margin=dict(l=10, r=10, t=40, b=40))
    for a in fig.layout.annotations[:2 * len(focos)]:
        a.update(font=dict(size=13, color=TEXTO_2))
    return fig
