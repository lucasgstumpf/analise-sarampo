"""Auditoria da vacinação nominal (passos 03 e 07): verificações que a gold não permite.

1. Documentos substituídos: quantas doses dizem substituir outro registro
   (codigo_documento_substituido) e quantos desses registros antigos continuam na base. Se
   continuam, a mesma dose conta duas vezes. A silver não guarda os códigos de documento, então
   esta parte lê a bronze (só as colunas de código, guardadas como hash num duckdb em disco;
   leva uns 20 minutos para os 36 GB de 2020+).
2. De onde vem a D1/D2 de crianças de 1 ano (numerador da cobertura, passo 19): por ano, descrição
   da dose no SI-PNI ("1ª Dose", "Única", "Dose"...) e ordem da dose do paciente na janela. As
   descrições sem número ("Dose") são classificadas pela ordem do paciente (DOSE_GRUPO, passo 09);
   "Única" vale como 1ª dose (DOSE_NUMERO, passo 07).
3. D1 de SCR em crianças de 1 ano: doses, crianças distintas e doses repetidas no mesmo dia, por ano.
4. Idades implausíveis (acima de 110 anos) por ano.

Entrada: data/bronze/sipni_doses/sipni_doses_sarampo_sipni_{AAAA}_{mmm}.csv  (passo 03; parte 1)
         data/silver/sipni_doses/vacinacao_sarampo_sipni.parquet             (passo 07; partes 2-4)
Saída:   data/gold/validacao/auditoria_nominal_{substituidos,origem_dose_1_ano,d1_repetidas,idades}.parquet
         (pequenas, versionáveis) e um resumo impresso
Uso:     python pipeline/utilitarios/auditar_vacinacao_nominal.py [--sem-bronze]
         (--sem-bronze: pula a parte 1, para rodar só sobre a silver)
"""

import argparse
import importlib
import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

SILVER = config.SILVER_SIPNI_DOSES / "vacinacao_sarampo_sipni.parquet"
SAIDA = config.GOLD / "validacao"
DOSE_GRUPO = importlib.import_module("09_gold_vacinacao").DOSE_GRUPO
SIGLAS_DILUENTE = importlib.import_module("07_silver_sipni_doses").SIGLAS_DILUENTE
PADRAO_MENSAL = importlib.import_module("07_silver_sipni_doses").PADRAO_MENSAL
SCR = "Tríplice viral (SCR)"


def substituidos(pasta_tmp: Path):
    """Parte 1, na bronze: hash de codigo_documento e de codigo_documento_substituido, mês a mês."""
    arquivos = sorted(a for a in config.BRONZE_SIPNI_DOSES.glob("sipni_doses_sarampo_sipni_*.csv")
                      if PADRAO_MENSAL.search(a.name))
    banco = pasta_tmp / "auditoria_substituidos.duckdb"
    banco.unlink(missing_ok=True)
    con = duckdb.connect(str(banco))
    con.execute(f"SET memory_limit='{config.DUCKDB_MEMORIA}'")
    con.execute(f"SET temp_directory='{pasta_tmp}'")
    con.execute("SET preserve_insertion_order=false")
    con.execute("CREATE TABLE b (arquivo VARCHAR, h UBIGINT, hs UBIGINT)")
    diluente = " OR ".join(f"upper(sigla_vacina) LIKE '{s}%'" for s in SIGLAS_DILUENTE)
    for arq in arquivos:
        con.execute(f"""
            INSERT INTO b
            SELECT '{arq.stem}', hash(codigo_documento),
                   CASE WHEN coalesce(codigo_documento_substituido, '') = '' THEN NULL
                        ELSE hash(codigo_documento_substituido) END
            FROM read_csv('{arq}', header = true, all_varchar = true)
            WHERE NOT ({diluente})""")
        print(f"  {arq.name}", flush=True)
    tabela = con.sql("""
        WITH docs AS (SELECT DISTINCT h FROM b),
             sub AS (SELECT DISTINCT hs FROM b WHERE hs IS NOT NULL)
        SELECT (SELECT count(*) FROM b) AS doses_sem_diluente,
               (SELECT count(*) FROM docs) AS documentos_distintos,
               (SELECT count(*) FROM b WHERE hs IS NOT NULL) AS doses_que_substituem,
               (SELECT count(*) FROM sub) AS documentos_substituidos_distintos,
               (SELECT count(*) FROM sub JOIN docs ON docs.h = sub.hs) AS substituidos_ainda_na_base
    """).df()
    con.close()
    banco.unlink(missing_ok=True)
    return tabela


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sem-bronze", action="store_true", help="pula a parte 1 (documentos substituídos)")
    args = parser.parse_args()

    SAIDA.mkdir(parents=True, exist_ok=True)
    pasta_tmp = config.DUCKDB_TMP / "auditoria"
    pasta_tmp.mkdir(parents=True, exist_ok=True)
    tabelas = {}
    if not args.sem_bronze:
        print("1. Lendo os códigos de documento da bronze...", flush=True)
        tabelas["substituidos"] = substituidos(pasta_tmp)

    con = duckdb.connect()
    con.execute(f"SET memory_limit='{config.DUCKDB_MEMORIA}'")
    con.execute(f"SET temp_directory='{pasta_tmp}'")
    con.execute(f"CREATE VIEW s AS SELECT *, {DOSE_GRUPO} AS dose_grupo FROM read_parquet('{SILVER}')")
    tabelas["origem_dose_1_ano"] = con.sql("""
        SELECT year(data_vacinacao) AS ano, vacina_tipo, dose_grupo, descricao_dose_vacina,
               least(ordem_dose_paciente, 3) AS ordem_dose_paciente, count(*) AS doses
        FROM s WHERE idade_paciente = 1 GROUP BY ALL ORDER BY ALL
    """).df()
    tabelas["d1_repetidas"] = con.sql(f"""
        WITH d AS (SELECT year(data_vacinacao) AS ano, codigo_paciente_anonimizado AS paciente,
                          data_vacinacao::DATE AS dia
                   FROM s WHERE idade_paciente = 1 AND vacina_tipo = '{SCR}' AND dose_grupo = '1ª dose'
                     AND data_vacinacao IS NOT NULL)
        SELECT ano, count(*) AS doses_d1, count(DISTINCT paciente) AS criancas,
               count(*) - count(DISTINCT (paciente, dia)) AS repetidas_mesmo_dia,
               round(100 * (count(*) - count(DISTINCT paciente)) / count(*), 2) AS pct_doses_alem_da_primeira
        FROM d GROUP BY ALL ORDER BY ALL
    """).df()
    tabelas["idades"] = con.sql("""
        SELECT year(data_vacinacao) AS ano, count(*) FILTER (WHERE idade_paciente > 110) AS doses_idade_maior_110,
               count(*) AS doses
        FROM s GROUP BY ALL ORDER BY ALL
    """).df()
    con.close()

    for nome, tabela in tabelas.items():
        tabela.to_parquet(SAIDA / f"auditoria_nominal_{nome}.parquet", index=False)
    if "substituidos" in tabelas:
        print("1. Documentos substituídos:\n", tabelas["substituidos"].T.to_string())
    origem = tabelas["origem_dose_1_ano"]
    scr = origem[origem["vacina_tipo"] == SCR]
    resumo = scr.pivot_table(index=["dose_grupo", "descricao_dose_vacina"], columns="ano", values="doses",
                             aggfunc="sum", fill_value=0)
    print("\n2. SCR em crianças de 1 ano, por grupo de dose e descrição:\n", resumo.to_string())
    print("\n3. D1 de SCR em crianças de 1 ano:\n", tabelas["d1_repetidas"].to_string(index=False))
    print("\n4. Idades acima de 110 anos:\n", tabelas["idades"].to_string(index=False))


if __name__ == "__main__":
    main()
