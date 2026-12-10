"""Tema comum dos gráficos da apresentação: paleta, classes de cor, layout e malha das UFs.

Todos os gráficos usam Plotly com o template simple_white e as mesmas classes de cor do
notebook 12: cobertura em escala divergente centrada na meta de 95% e incidência em escala
sequencial violeta. Assim mapas, mapas de calor e séries falam a mesma língua.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go

GOLD = Path(__file__).resolve().parents[2] / "data" / "gold"

# Paleta única: três matizes com significado fixo, expandidos em rampas do mesmo matiz.
#   azul    = 1ª dose (D1) e vacinação em geral
#   laranja = 2ª dose (D2) e, nos tons quentes, "abaixo da meta" / "não vacinado"
#   violeta = casos e incidência
AZUL, LARANJA, VIOLETA = "#2a78d6", "#eb6834", "#4a3aa7"
RAMPA_AZUL = ["#dbe8f8", "#a9c9f0", "#6fa3e6", "#2a78d6", "#174a8c"]
RAMPA_LARANJA = ["#fbdcc9", "#f5a77f", "#eb6834", "#c24a1c", "#8a3010"]
RAMPA_VIOLETA = ["#dcd6f5", "#b3a6ec", "#8270de", "#4a3aa7", "#241a66"]
TEXTO, TEXTO_2, APAGADO, GRADE, SEM_DADO = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#d9d8d2"
ZERO = "#efeee9"           # célula com valor zero (mais clara que "sem dado")
META = 95.0

# Cobertura: abaixo de 95% a cor aquece (rampa laranja) conforme se afasta da meta; de 95% para cima, azul
COBERTURA = dict(limites=[0, 70, 80, 90, 95, 100, np.inf],
                 cores=[RAMPA_LARANJA[4], RAMPA_LARANJA[3], RAMPA_LARANJA[1], RAMPA_LARANJA[0],
                        RAMPA_AZUL[1], RAMPA_AZUL[3]],
                 rotulos=["< 70%", "70-80%", "80-90%", "90-95%", "95-100%", "≥ 100%"])
# Incidência (casos por 100 mil hab.): rampa violeta, com o zero em cinza-claro
INCIDENCIA = dict(limites=[0, 1e-9, 0.1, 1, 5, 20, np.inf],
                  cores=[ZERO] + RAMPA_VIOLETA,
                  rotulos=["0", "> 0 a 0,1", "0,1-1", "1-5", "5-20", "≥ 20"])
# Histórico vacinal dos casos: vacinado no azul da vacinação, não vacinado no tom quente, ignorado em cinza
VACINAL = {"vacinado": AZUL, "não vacinado": RAMPA_LARANJA[3], "ignorado": SEM_DADO}
# Faixas etárias (ordenadas): tons da rampa violeta, do mais claro (mais novo) ao mais escuro
FAIXAS_IDADE = {"< 1 ano": RAMPA_VIOLETA[0], "1 ano": RAMPA_VIOLETA[1], "2-17": RAMPA_VIOLETA[2],
                "18+": RAMPA_VIOLETA[4]}

NOMES_MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]



def rotulo_mes(ano_mes: str) -> str:
    return f"{NOMES_MES[int(ano_mes[5:]) - 1]}/{ano_mes[:4]}"


def br(v, casas=1) -> str:
    """Número no formato brasileiro."""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- classes de cor
def classe(valores, escala) -> np.ndarray:
    """Índice da classe de cada valor (NaN fica NaN)."""
    v = np.asarray(valores, dtype=float)
    idx = np.digitize(v, escala["limites"][1:-1], right=False).astype(float)
    idx[np.isnan(v)] = np.nan
    return idx


def cor_classe(valores, escala, sem_dado=SEM_DADO) -> list[str]:
    return [sem_dado if np.isnan(i) else escala["cores"][int(i)] for i in classe(valores, escala)]


def escala_discreta(cores) -> list:
    """Escala do Plotly em degraus: z inteiro k (0..n-1) recebe cores[k]."""
    n = len(cores)
    return [x for k, c in enumerate(cores) for x in ((k / n, c), ((k + 1) / n, c))]


def barra_classes(escala, titulo, **kw) -> dict:
    n = len(escala["cores"])
    base = dict(title=dict(text=titulo, side="top"), tickvals=[k + 0.5 for k in range(n)],
                ticktext=escala["rotulos"], ticks="", outlinewidth=0, thickness=14, len=0.75)
    return {**base, **kw}


# ---------------------------------------------------------------- layout
def layout(fig: go.Figure, altura=520, largura=1150, **kw) -> go.Figure:
    kw.setdefault("margin", dict(l=10, r=10, t=30, b=10))
    fig.update_layout(template="simple_white", width=largura, height=altura, font=dict(size=14, color=TEXTO),
                      separators=",.", plot_bgcolor="white", paper_bgcolor="white",
                      hoverlabel=dict(bgcolor="white", font_size=13),
                      shapedefaults=dict(opacity=1, fillcolor="rgba(0,0,0,0)"), **kw)
    fig.update_xaxes(linecolor=GRADE, tickcolor=GRADE, tickfont=dict(color=TEXTO_2))
    fig.update_yaxes(linecolor=GRADE, tickcolor=GRADE, tickfont=dict(color=TEXTO_2), gridcolor=GRADE)
    return fig


def mostrar(fig: go.Figure):
    fig.show(config={"displayModeBar": False})


# ---------------------------------------------------------------- malha das UFs
def poligonos(geom):
    return [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]


def para_d3(geom):
    # O Plotly desenha mapas com o d3-geo, que espera o anel externo em sentido horário.
    def area(anel):
        x, y = np.asarray(anel)[:, 0], np.asarray(anel)[:, 1]
        return 0.5 * float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))
    for poligono in poligonos(geom):
        for k, anel in enumerate(poligono):
            if (area(anel) > 0) == (k == 0):
                anel.reverse()


def _arredondar(coords, casas=2):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], casas), round(coords[1], casas)]
    return [_arredondar(c, casas) for c in coords]


def malha_uf() -> dict:
    geo = json.loads((GOLD / "ibge" / "uf.json").read_text(encoding="utf-8"))
    for f in geo["features"]:
        f["geometry"]["coordinates"] = _arredondar(f["geometry"]["coordinates"])
        para_d3(f["geometry"])
        f["id"] = f["properties"]["codarea"]
    return geo


def mapa_uf(geo, valores: pd.Series, escala, titulo_legenda, hover: list[str]) -> go.Figure:
    """Mapa coroplético das UFs em classes. `valores` indexado pelo código da UF (2 dígitos)."""
    ids = [f["id"] for f in geo["features"]]
    v = valores.reindex(ids)
    fig = go.Figure(go.Choropleth(
        geojson=geo, locations=ids, z=classe(v, escala) + 0.5, zmin=0, zmax=len(escala["cores"]),
        colorscale=escala_discreta(escala["cores"]), text=hover, hovertemplate="%{text}<extra></extra>",
        marker_line_color="#c8c8c8", marker_line_width=0.6,
        colorbar=barra_classes(escala, titulo_legenda)))
    fig.update_geos(fitbounds="locations", visible=False)
    return fig


def titulos_paineis(fig: go.Figure, n: int):
    """Títulos de subgráfico discretos, alinhados à esquerda."""
    for a in fig.layout.annotations[:n]:
        a.update(font=dict(size=13, color=TEXTO_2), x=0, xanchor="left")


def hover_comum(fig: go.Figure):
    """Hover do mesmo x em todos os painéis empilhados (eixo x compartilhado)."""
    fig.update_layout(hovermode="x unified", hoversubplots="axis")


# ---------------------------------------------------------------- dimensões das UFs
REGIOES = ["Norte", "Nordeste", "Sudeste", "Sul", "Centro-Oeste"]


def ufs_meta() -> pd.DataFrame:
    """Sigla, nome, região e código de cada UF, na ordem do código do IBGE (a ordem oficial,
    que agrupa as UFs por região: Norte 11-17, Nordeste 21-29, Sudeste 31-35, Sul 41-43, Centro-Oeste 50-53)."""
    meta = json.loads((GOLD / "ibge" / "uf_meta.json").read_text(encoding="utf-8"))
    d = pd.DataFrame([{"codigo_uf": str(m["id"]), "uf": m["sigla"], "nome_uf": m["nome"],
                       "regiao": m["regiao"]["nome"]} for m in meta])
    return d.sort_values("codigo_uf").reset_index(drop=True)


def centroides_municipios() -> pd.DataFrame:
    """Centroide aproximado (média dos vértices do maior anel) de cada município, com código de 6 dígitos."""
    g = json.loads((GOLD / "ibge" / "municipios.json").read_text(encoding="utf-8"))
    linhas = []
    for f in g["features"]:
        aneis = [p[0] for p in poligonos(f["geometry"])]
        maior = np.asarray(max(aneis, key=len))
        linhas.append({"codigo_municipio": f["properties"]["codarea"][:6],
                       "lon": float(maior[:, 0].mean()), "lat": float(maior[:, 1].mean())})
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------- casos por mês de notificação
def casos_uf_mes() -> pd.DataFrame:
    """Casos confirmados e incidência por UF e mês **de notificação** (padrão da apresentação).

    A gold_integrada_uf_mes conta pelo mês de início dos sintomas; aqui recontamos pela data de notificação,
    com a UF de residência (de notificação, se vazia) e a mesma população mensal da gold integrada.
    Meses depois da última notificação do SINAN ficam fora."""
    g = pd.read_parquet(GOLD / "sinan" / "gold_sinan_notificacoes.parquet",
                        columns=["classificacao_final", "data_notificacao", "uf_residencia", "uf_notificacao"])
    c = g[g["classificacao_final"] == 1]
    uf = c["uf_residencia"].fillna(c["uf_notificacao"]).astype("Int64").astype("string")
    casos = (pd.DataFrame({"codigo_uf": uf, "ano_mes": c["data_notificacao"].dt.strftime("%Y-%m")})
             .dropna().groupby(["ano_mes", "codigo_uf"]).size().rename("casos_confirmados"))
    m = pd.read_parquet(GOLD / "integrada" / "gold_integrada_uf_mes.parquet",
                        columns=["nivel", "ano_mes", "codigo_uf", "uf", "nome_uf", "populacao_total"])
    m = m[m["nivel"] == "uf"].drop(columns="nivel")
    ultimo = c["data_notificacao"].max().strftime("%Y-%m")
    m = m[m["ano_mes"] <= ultimo]
    d = m.merge(casos.reset_index(), on=["ano_mes", "codigo_uf"], how="left")
    d["casos_confirmados"] = d["casos_confirmados"].fillna(0).astype(int)
    d["incidencia_100mil"] = 1e5 * d["casos_confirmados"] / d["populacao_total"]
    return d
