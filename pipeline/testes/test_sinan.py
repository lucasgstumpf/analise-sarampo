"""Passo 11: idade do SINAN e faixa etária."""

import unittest

import pandas as pd

from apoio import passo

p11 = passo("11_gold_sinan")


class TestIdade(unittest.TestCase):
    def test_unidades(self):
        codigos = pd.Series([4012, 3006, 2015, 1010, 4000, pd.NA], dtype="Int64")
        anos = p11.decodificar_idade(codigos)
        self.assertEqual(anos.iloc[0], 12)
        self.assertAlmostEqual(float(anos.iloc[1]), 0.5)
        self.assertEqual(anos.iloc[2], 0)   # dias
        self.assertEqual(anos.iloc[3], 0)   # horas
        self.assertEqual(anos.iloc[4], 0)   # 0 anos
        self.assertTrue(pd.isna(anos.iloc[5]))

    def test_codigo_sem_unidade_valida_fica_vazio(self):
        self.assertTrue(pd.isna(p11.decodificar_idade(pd.Series([5012], dtype="Int64")).iloc[0]))

    def test_faixas(self):
        idades = pd.Series([0.5, 1, 4.9, 5, 14, 15, 39, 40, 59, 60, 100])
        faixas = pd.cut(idades, p11.FAIXAS, labels=p11.ROTULOS_FAIXAS, right=False).astype(str).tolist()
        self.assertEqual(faixas, ["<1", "1-4", "1-4", "5-14", "5-14", "15-39", "15-39", "40-59", "40-59",
                                  "60+", "60+"])


if __name__ == "__main__":
    unittest.main()
