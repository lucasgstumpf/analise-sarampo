"""Importa os passos numerados (o nome começa por dígito, então não dá para usar import direto)."""

import importlib
import sys
from pathlib import Path

PIPELINE = Path(__file__).resolve().parent.parent
if str(PIPELINE) not in sys.path:
    sys.path.insert(0, str(PIPELINE))


def passo(nome: str):
    """passo("19_gold_demografia_cobertura") -> o módulo do passo."""
    return importlib.import_module(nome)
