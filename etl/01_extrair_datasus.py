"""Extração do DATASUS (FTP): SIH-RD, CNES-EP e CNES-ST -> parquet em texto, só São Carlos.

O SIH vai para dados/privado (fora do git), porque traz CEP e data de nascimento.
O 02_extrair_referencias.py gera a versão publicável, com bairro no lugar do CEP.
O SIA não é baixado de novo: usa o staging do TP1.
Uso: python etl/01_extrair_datasus.py
"""
import re
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import dbfread
import pandas as pd
import pyreaddbc

MUN = "354890"
DADOS = Path(__file__).resolve().parents[1] / "notebook" / "dados"
STG, PRIV, TMP = DADOS / "staging_tp2", DADOS / "privado", DADOS / "ftp"
FTP = "ftp://ftp.datasus.gov.br/dissemin/publicos/"
COLS = {
    "RD": ["N_AIH", "IDENT", "ANO_CMPT", "MES_CMPT", "MUNIC_RES", "MUNIC_MOV", "CNES", "PROC_REA", "DIAG_PRINC",
           "SEXO", "IDADE", "COD_IDADE", "DIAS_PERM", "VAL_TOT", "MORTE", "CAR_INT", "UTI_MES_TO",
           "DT_INTER", "DT_SAIDA", "NASC", "CEP"],
    "EP": ["CNES", "CODUFMUN", "IDEQUIPE", "TIPO_EQP", "NOME_EQP", "ID_AREA", "NOMEAREA", "ID_SEGM", "TIPOSEGM",
           "DT_ATIVA", "DT_DESAT", "MOTDESAT", "COMPETEN"],
    "ST": ["CNES", "CODUFMUN", "TP_UNID", "TPGESTAO", "VINC_SUS", "NAT_JUR", "TURNO_AT", "NIV_HIER", "REGSAUDE",
           "MICR_REG", "DISTRSAN", "COD_CEP", "COMPETEN"],
}
PASTA = {"RD": "SIHSUS/200801_/Dados/", "EP": "CNES/200508_/Dados/EP/", "ST": "CNES/200508_/Dados/ST/"}
FILTRO = {"RD": ["MUNIC_RES", "MUNIC_MOV"], "EP": ["CODUFMUN"], "ST": []}   # ST: SP inteiro
DESTINO = {"RD": (PRIV, "sih_rd"), "EP": (STG, "cnes_ep"), "ST": (STG, "cnes_st")}


def extrair(tarefa):
    grupo, ano, mes = tarefa
    pasta, tag = DESTINO[grupo]
    destino = pasta / f"{tag}_{ano}{mes:02d}.parquet"
    if destino.exists():
        return f"{destino.name}: já existe"
    nome = f"{grupo}SP{ano % 100:02d}{mes:02d}.dbc"
    dbc, dbf = TMP / nome, TMP / nome.replace(".dbc", ".dbf")
    for tentativa in range(4):
        try:
            urllib.request.urlretrieve(FTP + PASTA[grupo] + nome, dbc)
            break
        except OSError as e:
            if tentativa == 3:
                return f"{nome}: ERRO {e!r}"
            time.sleep(5 * (tentativa + 1))
    pyreaddbc.dbc2dbf(str(dbc), str(dbf))
    tabela = dbfread.DBF(str(dbf), encoding="iso-8859-1", char_decode_errors="ignore")
    faltam = [c for c in COLS[grupo] if c not in tabela.field_names]
    cols = [c for c in COLS[grupo] if c in tabela.field_names]
    total, linhas = 0, []
    for r in tabela:
        total += 1
        if not FILTRO[grupo] or any(str(r[c])[:6] == MUN for c in FILTRO[grupo]):
            linhas.append({c: str(r[c]).strip() if r[c] is not None else "" for c in cols})
    # o cabeçalho do DBF diz quantos registros existem: confere se a leitura não foi truncada
    if total != tabela.header.numrecords:
        return f"{nome}: ERRO leitura truncada ({total} de {tabela.header.numrecords})"
    pd.DataFrame(linhas, columns=cols).to_parquet(destino, index=False)
    dbc.unlink(), dbf.unlink()
    return f"{destino.name}: {len(linhas)} de {total} linhas" + (f" | AUSENTES {faltam}" if faltam else "")


if __name__ == "__main__":
    for d in (STG, PRIV, TMP):
        d.mkdir(parents=True, exist_ok=True)
    meses = [(a, m) for a in (2023, 2024) for m in range(1, 13)]
    tarefas = [("RD", a, m) for a, m in meses + [(2025, 1), (2025, 2), (2025, 3)]]   # AIHs apresentadas com atraso
    tarefas += [("EP", a, m) for a, m in meses] + [("ST", 2023, 12), ("ST", 2024, 12)]
    with ProcessPoolExecutor(4) as ex:
        res = list(ex.map(extrair, tarefas))
    print("\n".join(res))
    erros = [r for r in res if "ERRO" in r]
    raise SystemExit(f"{len(erros)} falhas" if erros else 0)
