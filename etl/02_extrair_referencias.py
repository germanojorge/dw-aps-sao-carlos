"""Referências (IBGE, CNES, CBO, CID-10, SIGTAP, ViaCEP) e versão publicável do SIH.

Guarda só o necessário, em CSV UTF-8 separado por vírgula. Nada é recalculado se o arquivo já existe.
O SIH publicável (staging_tp2/sih_rd_*.parquet) troca CEP por bairro e o nº da AIH por
um número sequencial sorteado, e descarta a data de nascimento.
Uso: python etl/02_extrair_referencias.py [--aceitar-cep-pendente]   (depois do 01)
Sem a opção, recusa gerar o SIH publicável enquanto houver CEP sem consulta.
"""
import io
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

import duckdb
import pandas as pd
import requests

MUN, MUN7 = "354890", "3548906"
ACEITAR_PENDENTES = "--aceitar-cep-pendente" in sys.argv   # ViaCEP bloqueou: segue com o cache parcial
MIN_BAIRRO = 20      # privacidade: bairros com menos internações que isso são agrupados
DADOS = Path(__file__).resolve().parents[1] / "notebook" / "dados"
REF, STG, PRIV, STG1 = DADOS / "referencia", DADOS / "staging_tp2", DADOS / "privado", DADOS / "staging"
# repositórios espelho fixados em um commit, para a carga ser reproduzível
CBO = "https://raw.githubusercontent.com/lucassmacedo/cbo-brasil/eb47e44cc8cb49a8da3c4e215610aa5ac139475e/csv/"
CID = ("https://raw.githubusercontent.com/cleytonferrari/CidDataSus/b6eb7d0fe8be752307741d156d67eacf539a186c/"
       "CIDImport/Repositorio/Resources/")
SIGTAP = "ftp://ftp2.datasus.gov.br/pub/sistemas/tup/downloads/TabelaUnificada_202412_v2501172121.zip"
TAB_CNES = "ftp://ftp.datasus.gov.br/dissemin/publicos/CNES/200508_/Auxiliar/TAB_CNES.zip"


def baixar(url):
    if url.startswith("ftp"):
        return urlopen(url, timeout=180).read()
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content


def se_faltar(nome, func):
    alvo = REF / nome
    if not alvo.exists():
        func().to_csv(alvo, index=False)
    print(f"{nome}: {len(pd.read_csv(alvo, dtype=str))} linhas")


def ibge_municipios():
    base = "https://servicodados.ibge.gov.br/api/"
    linhas = []
    for m in requests.get(base + "v1/localidades/municipios", timeout=60).json():
        micro = m.get("microrregiao") or {}
        meso = micro.get("mesorregiao") or {}
        ri = m.get("regiao-imediata") or {}
        rint = ri.get("regiao-intermediaria") or {}
        uf = rint.get("UF") or meso.get("UF") or {}
        linhas.append({"cod_municipio_7": str(m["id"]), "cod_municipio": str(m["id"])[:6], "municipio": m["nome"],
                       "microrregiao": micro.get("nome"), "mesorregiao": meso.get("nome"),
                       "regiao_imediata": ri.get("nome"), "regiao_intermediaria": rint.get("nome"),
                       "uf": uf.get("sigla"), "regiao": (uf.get("regiao") or {}).get("nome")})
    pop = requests.get(base + "v3/agregados/9514/periodos/2022/variaveis/93?localidades=N6[all]", timeout=120).json()
    pop = {s["localidade"]["id"]: s["serie"]["2022"] for s in pop[0]["resultados"][0]["series"]}
    df = pd.DataFrame(linhas)
    df["populacao_2022"] = df["cod_municipio_7"].map(pop)
    assert df.set_index("cod_municipio_7").loc[MUN7, "populacao_2022"] == "254857"
    return df


def cid(nome):
    return pd.read_csv(io.BytesIO(baixar(CID + nome)), sep=";", dtype=str, encoding="latin-1",
                       keep_default_na=False).pipe(lambda d: d[[c for c in d if not c.startswith("Unnamed")]])


def cbo(nome):
    return pd.read_csv(io.BytesIO(baixar(CBO + quote(nome))), sep=";", dtype=str, encoding="utf-8-sig")


_zips = {}


def zip_de(url):
    if url not in _zips:
        _zips[url] = zipfile.ZipFile(io.BytesIO(baixar(url)))
    return _zips[url]


def sigtap(arquivo, n_cod, n_nome):
    linhas = zip_de(SIGTAP).read(arquivo).decode("latin-1").splitlines()
    return pd.DataFrame([{"codigo": l[:n_cod], "nome": l[n_cod:n_cod + n_nome].strip()} for l in linhas])


def cnv(arquivo):
    """Tabelas .cnv do TabWin: rótulo em coluna fixa e o(s) código(s) no fim da linha."""
    z = zip_de(TAB_CNES)
    nome = next(n for n in z.namelist() if n.lower() == f"cnv/{arquivo.lower()}")
    out = []
    for l in z.read(nome).decode("latin-1").splitlines()[1:]:
        m = re.match(r"\s*\d+\s+(.+?)\s{1,}([\d\-z,]+)\s*$", l)
        if m:
            out += [{"codigo": c, "nome": m.group(1).strip()} for c in m.group(2).split(",") if c.isdigit()]
    return pd.DataFrame(out).drop_duplicates()


def api_cnes():
    q = " union ".join([f"select lpad(trim(CNES),7,'0') c from '{PRIV}/sih_rd_*.parquet'",
                        f"select lpad(trim(CNES),7,'0') from '{STG}/cnes_ep_*.parquet'",
                        f"select lpad(trim(PA_CODUNI),7,'0') from '{STG1}/sia_pa_*.parquet'"])
    cods = [r[0] for r in duckdb.sql(q + " order by 1").fetchall()]
    campos = ["nome_fantasia", "bairro_estabelecimento", "codigo_cep_estabelecimento", "codigo_tipo_unidade",
              "codigo_municipio", "latitude_estabelecimento_decimo_grau", "longitude_estabelecimento_decimo_grau",
              "descricao_turno_atendimento", "estabelecimento_possui_centro_cirurgico",
              "estabelecimento_possui_atendimento_hospitalar", "estabelecimento_possui_atendimento_ambulatorial",
              "descricao_natureza_juridica_estabelecimento"]

    def um(c):
        for t in range(4):
            try:
                r = requests.get(f"https://apidadosabertos.saude.gov.br/cnes/estabelecimentos/{int(c)}", timeout=30)
                if r.status_code == 404:
                    return {"cnes": c}
                r.raise_for_status()
                return {"cnes": c, **{k: r.json().get(k) for k in campos}}
            except (requests.RequestException, ValueError):
                time.sleep(2 * (t + 1))
        return None
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(um, cods))
    print("  API CNES: sem resposta em", sum(r is None for r in res), "de", len(cods))
    return pd.DataFrame([r for r in res if r], columns=["cnes"] + campos)


def ceps():
    """CEP -> bairro (ViaCEP). Fica em dados/privado; só os CEPs únicos, sem nenhum dado do paciente."""
    cache = PRIV / "cep_bairro.csv"
    feito = pd.read_csv(cache, dtype=str, keep_default_na=False) if cache.exists() else \
        pd.DataFrame(columns=["cep", "situacao", "bairro", "cod_municipio_7"])
    todos = [r[0] for r in duckdb.sql(
        f"select distinct CEP from '{PRIV}/sih_rd_*.parquet' where MUNIC_RES='{MUN}' "
        "and regexp_full_match(CEP,'[0-9]{8}')").fetchall()]
    faltam = sorted(set(todos) - set(feito.cep))
    print(f"ViaCEP: {len(todos)} CEPs únicos, {len(faltam)} a consultar", flush=True)
    s, novos = requests.Session(), []

    def gravar():
        pd.concat([feito, pd.DataFrame(novos, columns=feito.columns)]).to_csv(cache, index=False)
    for i, c in enumerate(faltam):
        for t in range(4):
            try:
                r = s.get(f"https://viacep.com.br/ws/{c}/json/", timeout=20)
                r.raise_for_status()
                j = r.json()
                sit = "inexistente" if j.get("erro") else "sem bairro" if not j.get("bairro") else \
                    "ok" if j.get("ibge") == MUN7 else "outro município"
                novos.append([c, sit, j.get("bairro", ""), j.get("ibge", "")])
                break
            except (requests.RequestException, ValueError):
                time.sleep(5 * (t + 1))
        else:      # a ViaCEP bloqueia o IP por excesso de consultas: guarda o que já tem e para, sem insistir
            gravar()
            raise SystemExit(f"ViaCEP parou de responder; faltam {len(faltam) - i} CEPs. Rode de novo mais tarde.")
        time.sleep(1)
        if i % 100 == 99:
            gravar()
            print(f"  {i + 1}/{len(faltam)}", flush=True)
    gravar()


def sih_publicavel():
    cache = f"read_csv('{PRIV}/cep_bairro.csv', all_varchar=true)"
    # só gera a versão publicável com todos os CEPs consultados, para não gravar bairro faltando em silêncio
    falta = duckdb.sql(f"select count(distinct CEP) from '{PRIV}/sih_rd_*.parquet' where MUNIC_RES='{MUN}' and "
                       f"regexp_full_match(CEP,'[0-9]{{8}}') and CEP not in (select cep from {cache})").fetchall()[0][0]
    if falta and not ACEITAR_PENDENTES:
        raise SystemExit(f"faltam {falta} CEPs no cache (use --aceitar-cep-pendente para seguir sem eles)")
    if falta:
        print(f"AVISO: {falta} CEPs sem consulta ficam sem bairro (\"Bairro não informado\" no DW)")
    con = duckdb.connect()
    rd = f"'{PRIV}/sih_rd_*.parquet'"
    # nº da AIH -> número sequencial em ordem sorteada; a correspondência só existe em dados/privado
    mapa = PRIV / "mapa_aih.parquet"
    if not mapa.exists():
        con.sql(f"""COPY (SELECT N_AIH, row_number() OVER (ORDER BY sorteio) AS ID_INTERNACAO
                          FROM (SELECT N_AIH, random() AS sorteio FROM (SELECT DISTINCT N_AIH FROM {rd}))) TO '{mapa}' (FORMAT parquet)""")
    # bairros com menos de MIN_BAIRRO internações de residentes em 2023-2024 viram "Outros bairros"
    con.sql(f"""CREATE TABLE cep AS
        WITH n AS (SELECT c.bairro, count(*) AS qtd FROM {rd} r JOIN {cache} c ON c.cep = r.CEP
                   WHERE r.MUNIC_RES = '{MUN}' AND r.IDENT <> '5' AND c.situacao = 'ok' AND right(c.cep, 3) < '900'
                     AND r.DT_INTER BETWEEN '20230101' AND '20241231' GROUP BY 1)
        SELECT c.cep, CASE WHEN n.qtd >= {MIN_BAIRRO} THEN c.bairro ELSE 'Outros bairros' END AS bairro
        FROM {cache} c LEFT JOIN n USING (bairro) WHERE c.situacao = 'ok'
          AND right(c.cep, 3) < '900'""")   # sufixo 900-999: caixa postal, agência, grande usuário (não é endereço)
    for p in sorted(PRIV.glob("sih_rd_*.parquet")):
        con.sql(f"""COPY (
            SELECT m.ID_INTERNACAO, r.* EXCLUDE (N_AIH, CEP, NASC),
                   CASE WHEN r.MUNIC_RES = '{MUN}' THEN c.bairro END AS BAIRRO_RES
            FROM '{p}' r JOIN '{mapa}' m USING (N_AIH) LEFT JOIN cep c ON c.cep = r.CEP
            ORDER BY m.ID_INTERNACAO, r.IDENT
        ) TO '{STG / p.name}' (FORMAT parquet)""")


if __name__ == "__main__":
    REF.mkdir(exist_ok=True)
    se_faltar("ibge_municipios_br.csv", ibge_municipios)
    for n in ["CAPITULOS", "GRUPOS", "CATEGORIAS", "SUBCATEGORIAS"]:
        se_faltar(f"cid10_{n.lower()}.csv", lambda: cid(f"CID-10-{n}.CSV"))
    for n, f in [("ocupacao", "Ocupacao"), ("familia", "Familia"), ("subgrupo", "SubGrupo"),
                 ("subgrupo_principal", "SubGrupo Principal"), ("grande_grupo", "Grande Grupo")]:
        se_faltar(f"cbo_{n}.csv", lambda: cbo(f"CBO2002 - {f}.csv"))
    for n, a, k, t in [("grupo", "tb_grupo.txt", 2, 100), ("subgrupo", "tb_sub_grupo.txt", 4, 100),
                       ("forma_organizacao", "tb_forma_organizacao.txt", 6, 100),
                       ("procedimento", "tb_procedimento.txt", 10, 250)]:
        se_faltar(f"sigtap_{n}.csv", lambda: sigtap(a, k, t))
    se_faltar("cnes_natureza_juridica.csv", lambda: cnv("NATJUR.CNV"))
    se_faltar("cnes_turno.csv", lambda: cnv("TurnosAt.CNV"))
    se_faltar("cnes_tipo_unidade.csv", lambda: cnv("TP_ESTAB.CNV"))
    se_faltar("cnes_regiao_saude_sp.csv", lambda: cnv("SP_regsaud.cnv"))   # código = município
    se_faltar("api_cnes_estabelecimentos_tp2.csv", api_cnes)
    try:
        ceps()
    except SystemExit as e:
        if not ACEITAR_PENDENTES:
            raise
        print(e)
    sih_publicavel()
