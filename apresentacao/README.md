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
- `secoes/`: um arquivo por seção, incluído com `{{< include >}}`. O `_` no início do nome evita que
  o Quarto tente renderizar a seção sozinha.
- `graficos/`: código das figuras. Cada slide de figura chama uma função daqui, para o `.qmd` ficar só
  com texto. `mapa_uf.py` gera o mapa de incidência por UF e `mapa_uf.js` é a barra de recorte,
  animação e pequenos múltiplos que roda no navegador.
- `estilo.scss`: ajustes de estilo sobre o tema padrão do reveal.js.
