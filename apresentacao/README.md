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
