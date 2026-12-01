"""Cria e povoa o DW executando os scripts SQL em ordem; não há regra de negócio aqui.

Uso: python etl/03_carregar_dw.py [pasta_de_dados]   (padrão: notebook/dados)
Os caminhos dentro dos .sql são relativos à pasta de dados. Sai com erro se alguma validação falhar.
"""
import os
import sys
import time
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
SQL = RAIZ / "sql"
ARQUIVOS = ["01_criar_tabelas.sql", "02_staging.sql", "03_povoar_dimensoes.sql", "04_povoar_fatos.sql",
            "05_validacao.sql"]

dados = Path(sys.argv[1] if len(sys.argv) > 1 else RAIZ / "notebook" / "dados").resolve()
os.chdir(dados)
banco = dados / "dw_aps_sao_carlos_tp2.duckdb"
banco.unlink(missing_ok=True)
con = duckdb.connect(str(banco))
for nome in ARQUIVOS:
    t = time.time()
    con.execute((SQL / nome).read_text(encoding="utf-8")).fetchall()
    print(f"{nome:28s} {time.time() - t:5.1f}s")

print("\nLinhas por tabela:")
for (tabela,) in con.execute("SELECT table_name FROM duckdb_tables() WHERE schema_name = 'main' AND "
                             "(table_name LIKE 'dim%' OR table_name LIKE 'fato%') ORDER BY 1").fetchall():
    print(f"  {tabela:28s} {con.execute(f'SELECT count(*) FROM {tabela}').fetchall()[0][0]:>9,}")

print("\nValidação:")
falhas = 0
for grupo, verif, esperado, obtido, ok in con.execute("SELECT * FROM validacao").fetchall():
    marca = {True: "ok  ", False: "FALHA", None: "  · "}[ok]
    falhas += ok is False
    print(f"  {marca} [{grupo}] {verif}: {obtido}" + (f" (esperado {esperado})" if ok is False else ""))
con.close()
sys.exit(1 if falhas else 0)
