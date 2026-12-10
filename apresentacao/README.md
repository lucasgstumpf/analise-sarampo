# Apresentação

Slides em [Quarto](https://quarto.org/) com reveal.js. Os slides com figuras rodam código Python
sobre `../data/gold`, então use o ambiente do projeto (`requirements-lock.txt` já traz `jupyter` e
`plotly`).

```bash
source ../.venv/bin/activate
cd apresentacao
quarto preview apresentacao.qmd   # visualização com recarga automática
quarto render apresentacao.qmd    # gera apresentacao.html
```

## Organização

- `apresentacao.qmd`: cabeçalho (formato, tema) e a ordem das seções.
- `secoes/`: um arquivo por seção, incluído com `{{< include >}}`; os resultados são divididos em quatro
  partes (`_04a` panorama, `_04b` surto, `_04c` cobertura e casos, `_04d` 2025 e 2026), cada uma com a
  própria célula de configuração. O `_` no início do nome evita que o Quarto tente renderizar a seção sozinha.
- `graficos/`: código das figuras, todas em Plotly a partir da gold. Cada slide de figura chama uma
  função daqui, para o `.qmd` ficar só com texto. `tema.py` concentra paleta (três matizes: azul =
  vacinação/D1, laranja = D2 e "abaixo da meta", violeta = casos), classes de cor, layout, malhas,
  centroides dos municípios e a contagem de casos por mês de notificação. `historico.py` (ondas
  1997-2026, cobertura por UF e mês, série nacional e linha do tempo com bolhas), `panorama.py`
  (cartograma hexagonal), `surto.py` (linha do tempo por UF), `municipios.py` (mapa bivariado e PCA),
  `perfil.py` (coordenadas paralelas), `vacinacao.py` (variação das doses entre anos) e `atualidade.py`
  (glifos dos casos de 2025-2026, gráfico de ícones e focos recentes) montam os gráficos;
  `mapa_uf.py`/`mapa_uf.js` e `mapa_casos.js` são os mapas com barra de recorte. As notas de cada slide
  dizem de qual notebook (e de qual autor) o gráfico foi adaptado, ou se é novo.
- `estilo.scss`: ajustes de estilo sobre o tema padrão do reveal.js.
