"""Gravação das tabelas da gold: o mesmo formato em todos os passos.

Cada tabela sai em .parquet (zstd, para a análise) e em .csv (UTF-8, para quem abre no
Excel/BI), sem índice. A gravação é atômica: escreve num arquivo temporário ao lado e só
então troca pelo definitivo, para que uma execução interrompida não deixe uma tabela pela
metade com o nome certo.

Uso nos passos:
    from functools import partial
    from comum.gold import salvar_tabela
    salvar = partial(salvar_tabela, GOLD_DIR)
    salvar("gold_exemplo", tabela)
"""

import os
from pathlib import Path

import pandas as pd


def salvar_tabela(pasta: Path, nome: str, tabela: pd.DataFrame, detalhe: str = "") -> None:
    """Grava `tabela` como pasta/nome.parquet e pasta/nome.csv e imprime o nº de linhas."""
    pasta.mkdir(parents=True, exist_ok=True)
    tabela = tabela.reset_index(drop=True)
    for extensao, gravar in [
        (".parquet", lambda caminho: tabela.to_parquet(caminho, index=False, compression="zstd")),
        (".csv", lambda caminho: tabela.to_csv(caminho, index=False, encoding="utf-8", lineterminator="\n")),
    ]:
        destino = pasta / f"{nome}{extensao}"
        tmp = destino.with_name(destino.name + ".tmp")
        gravar(tmp)
        os.replace(tmp, destino)
    print(f"{nome}: {len(tabela):,} linhas{detalhe}", flush=True)
