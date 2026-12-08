"""Passos 07 e 09: número e grupo da dose (base do numerador da cobertura)."""

import unittest

import duckdb
import pandas as pd

from apoio import passo

p07 = passo("07_silver_sipni_doses")
p09 = passo("09_gold_vacinacao")


def grupo(descricao: str, ordem: int = 1) -> str:
    """Aplica o DOSE_GRUPO do passo 09 a uma dose, com o dose_numero do passo 07."""
    numero = p07.numero_dose(pd.Series([descricao], dtype="string")).iloc[0]
    numero = "NULL" if pd.isna(numero) else int(numero)
    return duckdb.sql(f"""
        SELECT {p09.DOSE_GRUPO} FROM (SELECT '{descricao}' AS descricao_dose_vacina,
            {numero}::TINYINT AS dose_numero, {ordem} AS ordem_dose_paciente)""").fetchall()[0][0]


class TestNumeroDose(unittest.TestCase):
    def test_mapa_e_texto(self):
        descricoes = pd.Series(["1ª Dose", "Única", "Dose Zero", "2ª Dose Revacinação", "5ª Dose",
                                "3ª Dose Fracionada", "1ª Dose Revacinação Dobrada", "Dose", "Reforço",
                                "1º Reforço"], dtype="string")
        self.assertEqual(p07.numero_dose(descricoes).tolist(),
                         [1, 1, 0, 2, 5, 3, 1, pd.NA, pd.NA, pd.NA])


class TestGrupoDose(unittest.TestCase):
    def test_numero_da_descricao_vence_a_ordem(self):
        self.assertEqual(grupo("1ª Dose", ordem=2), "1ª dose")
        self.assertEqual(grupo("Única", ordem=3), "1ª dose")
        self.assertEqual(grupo("5ª Dose"), "3ª dose ou mais")

    def test_dose_sem_numero_usa_a_ordem(self):
        self.assertEqual(grupo("Dose", ordem=1), "1ª dose")
        self.assertEqual(grupo("Dose", ordem=2), "2ª dose")
        self.assertEqual(grupo("Dose", ordem=7), "3ª dose ou mais")

    def test_reforco_e_revacinacao(self):
        self.assertEqual(grupo("1º Reforço"), "Reforço/adicional")
        self.assertEqual(grupo("Revacinação"), "Reforço/adicional")
        self.assertEqual(grupo("Dose Adicional"), "Reforço/adicional")
        # revacinação com número é a dose daquele número
        self.assertEqual(grupo("1ª Dose Revacinação Dobrada", ordem=2), "1ª dose")
        self.assertEqual(grupo("2ª Dose Revacinação"), "2ª dose")

    def test_dose_zero(self):
        self.assertEqual(grupo("Dose Zero", ordem=1), "Dose zero")

    def test_silver_antiga_sem_dose_numero(self):
        """Silver gravada antes do passo 07 ler o número do texto: o 09 lê da descrição."""
        sql = duckdb.sql(f"""SELECT {p09.DOSE_GRUPO} FROM (SELECT '4ª Dose Fracionada' AS descricao_dose_vacina,
                             NULL::TINYINT AS dose_numero, 1 AS ordem_dose_paciente)""").fetchall()[0][0]
        self.assertEqual(sql, "3ª dose ou mais")


if __name__ == "__main__":
    unittest.main()
