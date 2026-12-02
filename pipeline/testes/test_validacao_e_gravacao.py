"""Passo 14 (tolerância e classificação) e comum/gold.py (gravação atômica)."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pandas as pd

from apoio import passo

p14 = passo("14_gold_validacao")
from comum.gold import salvar_tabela  # noqa: E402  (apoio põe pipeline/ no caminho)


class TestValidacao(unittest.TestCase):
    def comparar(self, gold, oficial, ano=2015):
        g = pd.DataFrame({"nivel": ["uf"], "codigo": ["SP"], "ano": [ano], "casos_confirmados": [gold], "obitos": [0]})
        r = pd.DataFrame({"nivel": ["uf"], "codigo": ["SP"], "ano": [ano], "casos_confirmados": [oficial], "obitos": [0]})
        return p14.comparar(g, r, range(2007, 2027))

    def classificar(self, t, conhecidas=""):
        with tempfile.TemporaryDirectory() as pasta:
            Path(pasta, "divergencias_conhecidas.csv").write_text(
                "referencia,metrica,nivel,codigo,ano,justificativa\n" + conhecidas, encoding="utf-8")
            with mock.patch.object(p14, "REFERENCIAS", Path(pasta)):
                return p14.classificar(t)

    def status(self, gold, oficial, ano=2015, conhecidas=""):
        t = self.classificar(self.comparar(gold, oficial, ano), conhecidas)
        return t.set_index("metrica").loc["casos_confirmados", "status"]

    def test_tolerancia_absoluta_e_relativa(self):
        self.assertEqual(self.status(110, 100), "OK")         # max(10, 5) = 10
        self.assertEqual(self.status(111, 100), "DIVERGENTE")
        self.assertEqual(self.status(1040, 1000), "OK")       # max(10, 50) = 50
        self.assertEqual(self.status(1051, 1000), "DIVERGENTE")

    def test_explicada_e_preliminar(self):
        linha = f"{p14.REF_CASOS},casos_confirmados,uf,SP,2015,motivo conhecido\n"
        self.assertEqual(self.status(200, 100, conhecidas=linha), "EXPLICADA")
        ano_recente = p14.config.DATA_CORTE.year
        self.assertEqual(self.status(200, 100, ano=ano_recente), "PRELIMINAR")


class TestGravacao(unittest.TestCase):
    def test_parquet_e_csv_sem_temporario(self):
        with tempfile.TemporaryDirectory() as pasta:
            pasta = Path(pasta) / "gold"
            tabela = pd.DataFrame({"a": [1, 2]}, index=[5, 6])
            salvar_tabela(pasta, "t", tabela)
            self.assertEqual(sorted(p.name for p in pasta.iterdir()), ["t.csv", "t.parquet"])
            self.assertEqual(pd.read_parquet(pasta / "t.parquet")["a"].tolist(), [1, 2])
            self.assertEqual((pasta / "t.csv").read_text(encoding="utf-8"), "a\n1\n2\n")


if __name__ == "__main__":
    unittest.main()
