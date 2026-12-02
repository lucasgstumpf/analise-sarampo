"""Auditoria da silver da vacinação nominal (passo 07): três verificações que a gold não permite.

1. Documentos substituídos: quantas doses dizem substituir outro registro (codigo_documento_substituido)
   e quantos desses registros antigos continuam na base. Se continuam, a mesma dose conta duas vezes.
2. De onde vem a D1/D2 de crianças de 1 ano (numerador da cobertura, passo 19): por ano, descrição
   da dose no SI-PNI ("1ª Dose", "Única", "Dose"...) e ordem da dose do paciente na janela. As
   descrições sem número ("Dose") são classificadas pela ordem do paciente (DOSE_GRUPO, passo 09);
   "Única" vale como 1ª dose (DOSE_NUMERO, passo 07).
3. Idades implausíveis (acima de 110 anos) por ano.

Entrada: data/silver/sipni_doses/vacinacao_sarampo_sipni.parquet  (passo 07)
Saída:   data/gold/validacao/auditoria_nominal_{substituidos,origem_dose_1_ano,idades}.parquet
         (pequenas, versionáveis) e um resumo impresso
Uso:     python pipeline/utilitarios/auditar_vacinacao_nominal.py
"""

import importlib
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

SILVER = config.SILVER_SIPNI_DOSES / "vacinacao_sarampo_sipni.parquet"
SAIDA = config.GOLD / "validacao"
DOSE_GRUPO = importlib.import_module("09_gold_vacinacao").DOSE_GRUPO


def main() -> None:
    SAIDA.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{config.DUCKDB_MEMORIA}'")
    con.execute(f"CREATE VIEW s AS SELECT *, {DOSE_GRUPO} AS dose_grupo FROM read_parquet('{SILVER}')")

    substituidos = con.sql("""
        WITH sub AS (SELECT DISTINCT codigo_documento_substituido AS doc FROM s
                     WHERE codigo_documento_substituido IS NOT NULL)
        SELECT (SELECT count(*) FROM s) AS doses,
               (SELECT count(*) FROM s WHERE codigo_documento_substituido IS NOT NULL) AS doses_que_substituem,
               (SELECT count(*) FROM sub) AS documentos_substituidos_distintos,
               (SELECT count(*) FROM s JOIN sub ON s.codigo_documento = sub.doc) AS substituidos_ainda_na_base
    """).df()
    origem = con.sql("""
        SELECT year(data_vacinacao) AS ano, vacina_tipo, dose_grupo, descricao_dose_vacina,
               least(ordem_dose_paciente, 3) AS ordem_dose_paciente, count(*) AS doses
        FROM s WHERE idade_paciente = 1 GROUP BY ALL ORDER BY ALL
    """).df()
    idades = con.sql("""
        SELECT year(data_vacinacao) AS ano, count(*) FILTER (WHERE idade_paciente > 110) AS doses_idade_maior_110,
               count(*) AS doses
        FROM s GROUP BY ALL ORDER BY ALL
    """).df()
    con.close()

    for nome, tabela in [("substituidos", substituidos), ("origem_dose_1_ano", origem), ("idades", idades)]:
        tabela.to_parquet(SAIDA / f"auditoria_nominal_{nome}.parquet", index=False)
    print("1. Documentos substituídos:\n", substituidos.T.to_string())
    scr = origem[origem["vacina_tipo"] == "Tríplice viral (SCR)"]
    resumo = scr.pivot_table(index=["dose_grupo", "descricao_dose_vacina"], columns="ano", values="doses",
                             aggfunc="sum", fill_value=0)
    print("\n2. SCR em crianças de 1 ano, por grupo de dose e descrição:\n", resumo.to_string())
    print("\n3. Idades acima de 110 anos:\n", idades.to_string(index=False))


if __name__ == "__main__":
    main()
