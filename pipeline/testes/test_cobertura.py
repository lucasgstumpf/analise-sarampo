"""Passo 19: numerador (sem repetidas no mesmo dia, crianças distintas) e população-alvo."""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import duckdb
import pandas as pd

from apoio import passo

p19 = passo("19_gold_demografia_cobertura")
SCR, SCRV = p19.SCR, p19.SCRV


def dose(paciente, data, vacina=SCR, descricao="1ª Dose", municipio="355030", idade=1):
    numero = {"1ª Dose": 1, "2ª Dose": 2, "Única": 1}.get(descricao)
    return {"codigo_paciente_anonimizado": paciente, "data_vacinacao": pd.Timestamp(data),
            "codigo_municipio_estabelecimento": municipio, "vacina_tipo": vacina,
            "descricao_dose_vacina": descricao, "dose_numero": numero, "ordem_dose_paciente": 1,
            "idade_paciente": idade, "ano_mes": data[:7]}


class TestNumerador(unittest.TestCase):
    def rodar(self, doses):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "silver.parquet"
            df = pd.DataFrame(doses)
            df["dose_numero"] = df["dose_numero"].astype("Int8")
            df.to_parquet(arquivo, index=False)
            with mock.patch.object(p19, "SILVER_DOSES", arquivo):
                con = duckdb.connect()
                tabela, meses = p19.doses_nominais(con)
                con.close()
        return tabela, meses

    def test_mesmo_dia_conta_uma_vez(self):
        t, _ = self.rodar([dose("a", "2021-03-10"), dose("a", "2021-03-10", municipio="355040"),
                           dose("b", "2021-03-10")])
        self.assertEqual(int(t["doses_d1"].sum()), 2)
        self.assertEqual(int(t["criancas_d1"].sum()), 2)

    def test_d2_scr_e_tetra_no_mesmo_dia_contam_uma_vez(self):
        t, _ = self.rodar([dose("a", "2021-06-01", descricao="2ª Dose"),
                           dose("a", "2021-06-01", vacina=SCRV, descricao="Única")])
        self.assertEqual(int(t["doses_d2"].sum()), 1)
        self.assertEqual(int(t["doses_d1"].sum()), 0)  # a tetra é D2, mesmo "Única"

    def test_d1_em_dias_diferentes_conta_doses_e_uma_crianca(self):
        t, _ = self.rodar([dose("a", "2021-02-01"), dose("a", "2021-08-01", municipio="355040")])
        self.assertEqual(int(t["doses_d1"].sum()), 2)
        self.assertEqual(int(t["criancas_d1"].sum()), 1)
        # a criança fica no município e no mês da primeira dose do ano
        primeira = t[t["criancas_d1"] > 0]
        self.assertEqual(primeira[["ano_mes", "codigo_municipio"]].values.tolist(), [["2021-02", "355030"]])

    def test_so_criancas_de_1_ano(self):
        t, _ = self.rodar([dose("a", "2021-02-01", idade=2), dose("b", "2021-02-01")])
        self.assertEqual(int(t["doses_d1"].sum()), 1)

    def test_meses_do_ultimo_ano(self):
        _, meses = self.rodar([dose("a", "2021-02-01"), dose("b", "2021-09-15")])
        self.assertEqual(meses, 9)


class TestPopulacaoAlvo(unittest.TestCase):
    nv = pd.DataFrame({"ano": [2020, 2021, 2021], "codigo_municipio": ["355030", "355030", "355040"],
                       "situacao": ["definitivo"] * 3, "nascidos_vivos": [1000, 900, 50]})

    def test_ano_anterior_e_ano_parcial(self):
        doses = pd.DataFrame({"ano": [2021, 2022], "codigo_municipio": ["355030", "355030"],
                              "doses_d1": [950, 450], "doses_d2": [0, 0], "criancas_d1": [940, 450],
                              "criancas_d2": [0, 0]})
        cob = p19.cobertura_nominal(doses, self.nv, meses_ultimo_ano=6)
        a = cob[(cob["ano"] == 2021) & (cob["codigo_municipio"] == "355030")].iloc[0]
        self.assertEqual(a["ano_sinasc_populacao_alvo"], 2020)
        self.assertEqual(a["populacao_alvo"], 1000)
        b = cob[(cob["ano"] == 2022) & (cob["codigo_municipio"] == "355030")].iloc[0]
        self.assertEqual(b["ano_sinasc_populacao_alvo"], 2021)
        self.assertEqual(b["populacao_alvo"], 450)  # 900 x 6/12
        self.assertEqual(b["meses_com_dados"], 6)

    def test_sem_sinasc_do_ano_anterior_usa_o_mais_recente(self):
        doses = pd.DataFrame({"ano": [2024], "codigo_municipio": ["355030"], "doses_d1": [1],
                              "doses_d2": [0], "criancas_d1": [1], "criancas_d2": [0]})
        cob = p19.cobertura_nominal(doses, self.nv, meses_ultimo_ano=12)
        self.assertEqual(int(cob["ano_sinasc_populacao_alvo"].iloc[0]), 2021)

    def test_percentuais(self):
        tab = pd.DataFrame({"doses_d1": [95, 10], "doses_d2": [80, 0], "criancas_d1": [90, 10],
                            "criancas_d2": [80, 0], "populacao_alvo": [100.0, 0.0]})
        r = p19.calcular_percentuais(tab)
        self.assertEqual(r["cobertura_d1_percentual"].tolist()[0], 95.0)
        self.assertEqual(r["cobertura_criancas_d1_percentual"].tolist()[0], 90.0)
        self.assertTrue(pd.isna(r["cobertura_d1_percentual"].iloc[1]))  # sem população-alvo


if __name__ == "__main__":
    unittest.main()
