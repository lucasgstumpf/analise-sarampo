"""Passo 21: incidência, abandono, meta e defasagens pelo ano de calendário."""

import unittest

import numpy as np
import pandas as pd

from apoio import passo

p21 = passo("21_gold_integrada")


class TestDerivados(unittest.TestCase):
    def tabela(self):
        return pd.DataFrame({
            "codigo_uf": ["35"] * 5, "ano": [2015, 2016, 2017, 2019, 2020],
            "cobertura_d1_percentual": [100.0, 90.0, 80.0, 96.0, 0.0],
            "cobertura_d2_percentual": [80.0, np.nan, 60.0, 96.0, 10.0],
            "casos_confirmados": [0, 1, 2, 3, 4],
            "populacao_total": [1e5, 1e5, 0, 1e5, 1e5],
        })

    def test_indicadores(self):
        r = p21.acrescentar_derivados(self.tabela(), "codigo_uf").set_index("ano")
        self.assertEqual(r.loc[2015, "abandono_percentual"], 20.0)
        self.assertTrue(pd.isna(r.loc[2020, "abandono_percentual"]))        # D1 = 0
        self.assertTrue(pd.isna(r.loc[2017, "incidencia_100mil"]))         # população 0
        self.assertEqual(r.loc[2016, "incidencia_100mil"], 1.0)
        self.assertTrue(bool(r.loc[2019, "meta_d1_atingida"]))
        self.assertFalse(bool(r.loc[2016, "meta_d1_atingida"]))
        self.assertTrue(pd.isna(r.loc[2016, "meta_d2_atingida"]))

    def test_defasagem_pelo_ano_de_calendario(self):
        r = p21.acrescentar_derivados(self.tabela(), "codigo_uf").set_index("ano")
        self.assertEqual(r.loc[2016, "cobertura_d1_ano_anterior"], 100.0)
        self.assertTrue(pd.isna(r.loc[2019, "cobertura_d1_ano_anterior"]))  # 2018 não existe
        self.assertEqual(r.loc[2020, "cobertura_d1_ano_anterior"], 96.0)
        # média só com os 3 anos anteriores completos
        self.assertTrue(pd.isna(r.loc[2019, "cobertura_d1_media_3_anos_anteriores"]))  # falta 2018
        self.assertTrue(pd.isna(r.loc[2017, "cobertura_d1_media_3_anos_anteriores"]))  # falta 2014


if __name__ == "__main__":
    unittest.main()
