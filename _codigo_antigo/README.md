# Código antigo (arquivado)

Nada aqui é usado pelo pipeline. Fica guardado para consulta.

- `data/`: os scripts da primeira versão, antes da arquitetura medalhão (`pipeline/`).
- `pipeline_utilitarios/`: utilitários que já cumpriram o papel. `migrar_estrutura_antiga.py`
  moveu os dados para a estrutura atual (uma vez só); `filtrar_mes_manual.py` e
  `ver_primeiras_linhas.py` trabalhavam sobre a base de jan/2026 baixada à mão
  (`data/bronze/sipni_manual/`, que não existe mais). Eles não rodam mais como estão: dependem
  de `config.BRONZE_SIPNI_MANUAL`, que saiu do `config.py`.

## Migração da estrutura antiga (registro)

Antes desta reorganização os dados ficavam em `data/sarampo/{raw,processed}`,
`data/vacinacao/{raw,processed}` e `data/geo`. O utilitário abaixo move tudo para as
pastas novas, sem baixar de novo e sem apagar dados, e corrige os caminhos gravados no
manifesto do passo 03:

```
python pipeline/utilitarios/migrar_estrutura_antiga.py              # simulação: só lista
python pipeline/utilitarios/migrar_estrutura_antiga.py --executar   # move de verdade
```

| Antes | Depois |
|---|---|
| `data/sarampo/raw/` | `data/bronze/sinan_sarampo/` |
| `data/sarampo/processed/` | `data/silver/sinan_sarampo/` |
| `data/vacinacao/raw/` (CPNI/DPNI) | `data/bronze/sipni_historico/` |
| `data/vacinacao/processed/` (CPNI/DPNI) | `data/silver/sipni_historico/` |
| `data/vacinacao/processed/sipni_doses_sarampo_sipni_*` | `data/bronze/sipni_doses/` |
| `data/vacinacao/processed/_auditoria/` | `data/bronze/sipni_doses/_auditoria/` (o `processamento_resumo.json` vai para `data/silver/sipni_doses/_auditoria/`) |
| `data/vacinacao/processed/silver/` | `data/silver/sipni_doses/` |
| `data/vacinacao/processed/gold/` | `data/gold/vacinacao/` |
| outros arquivos de `data/vacinacao/{raw,processed}` | `data/bronze/sipni_manual/` |
| `data/geo/{uf,municipios,uf_meta}.json` | `data/bronze/ibge/` |
| `data/geo/populacao_municipios.csv` | `data/silver/ibge/` |

Correspondência com os scripts antigos (as versões antigas ficaram guardadas em
`_codigo_antigo/`, na raiz do projeto, e podem ser apagadas quando o pipeline novo estiver
conferido):

| Antes | Depois |
|---|---|
| `data/datasus_lib.py` | `pipeline/comum/datasus.py` (download/conversão) |
| `data/dbc_puro.py` | `pipeline/comum/dbc_puro.py` |
| `data/sarampo/extract.py` | `01_bronze_sinan_sarampo.py` + `05_silver_sinan_sarampo.py` |
| `data/vacinacao/extract_historico.py` | `02_bronze_sipni_historico.py` + `06_silver_sipni_historico.py` |
| `data/vacinacao/extract_recentes.py` | `03_bronze_sipni_doses.py` |
| `data/geo/baixar_malhas.py` | `04_bronze_ibge.py` + `08_silver_ibge.py` |
| `data/vacinacao/processar_vacinacao.py` | `07_silver_sipni_doses.py` |
| `data/vacinacao/gerar_gold.py` | `09_gold_vacinacao.py` |
| `data/vacinacao/filtrar_sarampo.py` | `utilitarios/filtrar_mes_manual.py` |
| `data/vacinacao/ver_primeiras_linhas.py` | `utilitarios/ver_primeiras_linhas.py` |
| de-para de colunas espalhados nos scripts | `comum/dicionarios.py` |
