"""Passo 13: indicador da 1ª dose no CPNI, código de município e o DF de 2004-2012."""

import unittest

import pandas as pd

from apoio import passo

p13 = passo("13_gold_sipni_historico")


class TestIndicadorD1(unittest.TestCase):
    def test_periodos(self):
        self.assertTrue(p13.indicador_d1(1998, "018", "01"))
        self.assertFalse(p13.indicador_d1(1998, "021", "01"))
        self.assertTrue(p13.indicador_d1(2003, "021", "01"))
        self.assertTrue(p13.indicador_d1(2008, "021", "D1"))
        self.assertFalse(p13.indicador_d1(2008, "021", "01"))  # outra população-alvo
        self.assertTrue(p13.indicador_d1(2015, "021", ""))
        self.assertFalse(p13.indicador_d1(2015, "098", ""))


class TestMunicipio(unittest.TestCase):
    def test_6_digitos(self):
        s = pd.Series(["3550308", "355030", " 5300108 "], dtype="string")
        self.assertEqual(p13.municipio_6_digitos(s).tolist(), ["355030", "355030", "530010"])


class TestDistritoFederal(unittest.TestCase):
    def cob(self, ano):
        return pd.DataFrame({
            "ano": [ano] * 4,
            "codigo_municipio": pd.Series(["537000", "537001", "530010", "355030"], dtype="string"),
            "codigo_imunobiologico": ["021"] * 4,
            "doses_aplicadas": [30_000, 9_324, 0, 100],
            "populacao_alvo": [None, None, 43_930, 110],
            "indicador_d1_sarampo": [False, False, False, True],
        })

    def test_junta_em_brasilia_e_entra_no_indicador(self):
        r = p13.juntar_distrito_federal(self.cob(2011))
        df = r[r["codigo_municipio"] == "530010"]
        self.assertEqual(len(df), 3)
        self.assertTrue(df["indicador_d1_sarampo"].all())
        cobertura = 100 * df["doses_aplicadas"].sum() / df["populacao_alvo"].sum()
        self.assertAlmostEqual(round(cobertura, 2), 89.52)
        self.assertTrue(r.loc[r["codigo_municipio"] == "355030", "indicador_d1_sarampo"].all())

    def test_fora_de_2004_2012_o_indicador_nao_muda(self):
        r = p13.juntar_distrito_federal(self.cob(2013))
        self.assertFalse(r.loc[r["codigo_municipio"] == "530010", "indicador_d1_sarampo"].any())


if __name__ == "__main__":
    unittest.main()
