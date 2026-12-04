"""Números citados no relatório e nos slides do TP2: cada um sai de uma consulta ao DW (nada digitado à mão).

A comparação externa vem do agregado oficial em notebook/dados/referencia/ripsa_mgdi_ms_qu3_agregado.csv,
extraído do arquivo MGDI.MS.QU3 (RIPSA MRB.4.02) publicado em dadosabertos.saude.gov.br.
"""
import csv
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[2]


def calcular(DB):
    DB = Path(DB)
    TP1 = RAIZ / "notebook" / "dados" / "dw_aps_sao_carlos.duckdb"
    con = duckdb.connect(str(DB), read_only=True)
    con.execute(f"ATTACH '{TP1}' AS tp1 (READ_ONLY)")
    um = lambda sql: con.execute(sql).fetchall()[0][0]
    RES = """FROM fato_internacao f JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
             JOIN dim_diagnostico g USING (sk_diagnostico) JOIN dim_data d ON d.sk_data = f.sk_data_internacao
             JOIN dim_perfil_paciente p USING (sk_perfil) WHERE l.cod_municipio = '354890'"""
    N = {
        "linhasInternacao": um("SELECT count(*) FROM fato_internacao"),
        "linhasProducao": um("SELECT count(*) FROM fato_producao_ambulatorial"),
        "linhasProducaoTP": um("SELECT count(*) FROM tp1.fato_producao_ambulatorial"),
        "linhasEquipe": um("SELECT count(*) FROM fato_equipe_ativa_mensal"),
        "residentesVinteTres": um(f"SELECT count(*) {RES} AND d.ano = 2023"),
        "residentesVinteQuatro": um(f"SELECT count(*) {RES} AND d.ano = 2024"),
        "residentesTPVinteTres": um("""SELECT count(*) FROM tp1.fato_internacao f JOIN tp1.dim_tempo t USING (sk_tempo)
            JOIN tp1.dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia WHERE l.cod_municipio='354890' AND t.ano=2023"""),
        "residentesTPVinteQuatro": um("""SELECT count(*) FROM tp1.fato_internacao f JOIN tp1.dim_tempo t USING (sk_tempo)
            JOIN tp1.dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia WHERE l.cod_municipio='354890' AND t.ano=2024"""),
        "atrasadas": um(f"""SELECT count(*) FROM read_parquet('{DB.parent}/staging_tp2/sih_rd_2025*.parquet')
            WHERE IDENT <> '5' AND MUNIC_RES = '354890' AND DT_INTER LIKE '2024%'"""),
        "icsapVinteTres": um(f"SELECT count(*) {RES} AND g.icsap = 'Sim' AND d.ano = 2023"),
        "icsapVinteQuatro": um(f"SELECT count(*) {RES} AND g.icsap = 'Sim' AND d.ano = 2024"),
        "icsapPctTotal": um(f"SELECT 100.0 * count_if(g.icsap = 'Sim') / count(*) {RES}"),
        "icsapMesMax": um(f"SELECT max(n) FROM (SELECT count(*) n {RES} AND g.icsap = 'Sim' GROUP BY d.ano, d.mes)"),
        "icsapMesMin": um(f"SELECT min(n) FROM (SELECT count(*) n {RES} AND g.icsap = 'Sim' GROUP BY d.ano, d.mes)"),
        "pctCerebro": um(f"SELECT 100.0 * count_if(g.grupo_icsap LIKE '12%') / count(*) {RES} AND g.icsap = 'Sim'"),
        "pctCardiaca": um(f"SELECT 100.0 * count_if(g.grupo_icsap LIKE '11%') / count(*) {RES} AND g.icsap = 'Sim'"),
        "pctPulmonar": um(f"SELECT 100.0 * count_if(g.grupo_icsap LIKE '08%') / count(*) {RES} AND g.icsap = 'Sim'"),
        "pctAVCnaoEsp": um(f"SELECT 100.0 * count_if(g.cid = 'I64') / count(*) {RES} AND g.grupo_icsap LIKE '12%'"),
        "bronquiolite": um(f"SELECT count(*) {RES} AND g.categoria_cod = 'J21' AND p.faixa_etaria = '00-04'"),
        "idososAVCH": um(f"SELECT count(*) {RES} AND g.icsap='Sim' AND d.ano=2024 AND p.ciclo_vida='Idoso' AND g.categoria_cod='I64' AND p.sexo='M'"),
        "idososAVCM": um(f"SELECT count(*) {RES} AND g.icsap='Sim' AND d.ano=2024 AND p.ciclo_vida='Idoso' AND g.categoria_cod='I64' AND p.sexo='F'"),
        "diasICH": um(f"SELECT avg(f.dias_permanencia) {RES} AND d.ano=2024 AND p.ciclo_vida='Idoso' AND g.categoria_cod='I50' AND p.sexo='M'"),
        "diasICM": um(f"SELECT avg(f.dias_permanencia) {RES} AND d.ano=2024 AND p.ciclo_vida='Idoso' AND g.categoria_cod='I50' AND p.sexo='F'"),
        "eSF": um("""SELECT max(n) FROM (SELECT count(*) n FROM fato_equipe_ativa_mensal JOIN dim_equipe USING (sk_equipe)
            WHERE categoria_equipe = 'Saúde da Família' GROUP BY sk_mes)"""),
        "eSFmin": um("""SELECT min(n) FROM (SELECT count(*) n FROM fato_equipe_ativa_mensal JOIN dim_equipe USING (sk_equipe)
            WHERE categoria_equipe = 'Saúde da Família' GROUP BY sk_mes)"""),
        "eAPini": um("""SELECT count(*) FROM fato_equipe_ativa_mensal JOIN dim_equipe USING (sk_equipe) JOIN dim_mes USING (sk_mes)
            WHERE tipo_equipe_cod = '76' AND ano = 2023 AND mes = 1"""),
        "eAPfim": um("""SELECT count(*) FROM fato_equipe_ativa_mensal JOIN dim_equipe USING (sk_equipe) JOIN dim_mes USING (sk_mes)
            WHERE tipo_equipe_cod = '76' AND ano = 2024 AND mes = 12"""),
        "populacao": um("SELECT populacao_municipio_2022 FROM dim_localidade WHERE cod_municipio='354890' AND bairro='Bairro não informado'"),
        "procAprovados": um("""SELECT sum(qtd_aprovada) FROM fato_producao_ambulatorial JOIN dim_estabelecimento USING (sk_estabelecimento)
            WHERE cod_municipio = '354890'"""),
        "pctDiagnostico": um("""SELECT 100.0 * sum(qtd_aprovada) FILTER (WHERE grupo_cod = '02') / sum(qtd_aprovada)
            FROM fato_producao_ambulatorial JOIN dim_estabelecimento USING (sk_estabelecimento)
            JOIN dim_procedimento USING (sk_procedimento) WHERE cod_municipio = '354890'"""),
        "pctBairro": um("""SELECT 100.0 * count_if(l.bairro NOT IN ('Bairro não informado','Outros bairros')) / count(*)
            FROM fato_internacao f JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia WHERE l.cod_municipio='354890'"""),
        "nBairros": um("SELECT count(*) FROM dim_localidade WHERE cod_municipio='354890' AND bairro NOT IN ('Bairro não informado','Outros bairros')"),
        "siaIgnorado": um("SELECT count(*) FROM read_parquet('" + str(DB.parent) + "/staging/sia_pa_*.parquet') WHERE PA_MUNPCN LIKE '999999%'"),
        "checagens": um("SELECT count(*) FROM validacao WHERE ok"),
        "checagensFalha": um("SELECT count(*) FROM validacao WHERE NOT ok"),
    }
    for t in ["dim_data", "dim_mes", "dim_equipe", "dim_estabelecimento", "dim_localidade", "dim_procedimento",
              "dim_diagnostico", "dim_perfil_paciente", "dim_cbo", "dim_junk_internacao"]:
        N["n" + "".join(p.capitalize() for p in t.split("_")[1:])] = um(f"SELECT count(*) - 1 FROM {t}")

    # faixas usadas para descrever variação sem adjetivos vagos
    ICS = f"{RES} AND g.icsap = 'Sim'"
    N["icsapTriMediaMin"] = um(f"SELECT min(n) / 3.0 FROM (SELECT count(*) n {ICS} GROUP BY d.ano, d.trimestre)")
    N["icsapTriMediaMax"] = um(f"SELECT max(n) / 3.0 FROM (SELECT count(*) n {ICS} GROUP BY d.ano, d.trimestre)")
    N["icsapVariacaoAnual"] = 100.0 * (N["icsapVinteQuatro"] - N["icsapVinteTres"]) / N["icsapVinteTres"]
    N["pctTresGrupos"] = N["pctCerebro"] + N["pctCardiaca"] + N["pctPulmonar"]
    N["taxaMesMin"] = um(f"SELECT min(n) * 10000.0 / {N['populacao']} FROM (SELECT count(*) n {ICS} GROUP BY d.ano, d.mes)")
    N["taxaMesMax"] = um(f"SELECT max(n) * 10000.0 / {N['populacao']} FROM (SELECT count(*) n {ICS} GROUP BY d.ano, d.mes)")
    # 3.500 pessoas por eSF: Nota Técnica nº 2/2025-SAPS/MS (também NT 301/2022).
    N["parametroEquipe"] = 3500
    N["coberturaESF"] = 100.0 * N["eSF"] * N["parametroEquipe"] / N["populacao"]
    N["bronquiolitePct"] = um(f"""SELECT 100.0 * count_if(g.categoria_cod = 'J21') / count(*) {ICS} AND p.faixa_etaria = '00-04'""")
    # definições explícitas pedidas na revisão (pctBairro redefinido: inclui "Outros bairros", que também têm bairro)
    N["pctBairro"] = um(f"SELECT 100.0 * count_if(l.bairro <> 'Bairro não informado') / count(*) {RES}")
    N["pctBairroNomeado"] = um(
        f"SELECT 100.0 * count_if(l.bairro NOT IN ('Bairro não informado', 'Outros bairros')) / count(*) {RES}")
    N["pctBairroOutros"] = um(f"SELECT 100.0 * count_if(l.bairro = 'Outros bairros') / count(*) {RES}")
    GRAU = f"""FROM fato_internacao f JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
              JOIN dim_diagnostico g USING (sk_diagnostico) JOIN dim_data d ON d.sk_data = f.sk_data_internacao
              JOIN dim_junk_internacao j USING (sk_junk)
              WHERE l.cod_municipio = '354890' AND d.ano IN (2023, 2024)"""
    N["valorIcsap"] = float(um(f"SELECT sum(f.valor_total) {GRAU} AND g.icsap = 'Sim'"))
    N["valorIcsapMilhoes"] = N["valorIcsap"] / 1e6
    N["valorMedioIcsap"] = um(f"SELECT sum(f.valor_total) / count(*) {GRAU} AND g.icsap = 'Sim'")
    N["valorMedioNao"] = um(f"SELECT sum(f.valor_total) / count(*) {GRAU} AND g.icsap = 'Não'")
    N["obitosIcsap"] = um(f"SELECT count(*) {GRAU} AND g.icsap = 'Sim' AND j.obito = 'Sim'")
    N["utiIcsap"] = um(f"SELECT count(*) {GRAU} AND g.icsap = 'Sim' AND j.uti = 'Sim'")
    N["medianaIcsap"] = um(f"SELECT median(f.dias_permanencia) {GRAU} AND g.icsap = 'Sim'")
    N["medianaNao"] = um(f"SELECT median(f.dias_permanencia) {GRAU} AND g.icsap = 'Não'")
    N["pctObitoIcsap"] = um(f"SELECT 100.0 * count_if(j.obito = 'Sim') / count(*) {GRAU} AND g.icsap = 'Sim'")
    N["pctUtiIcsap"] = um(f"SELECT 100.0 * count_if(j.uti = 'Sim') / count(*) {GRAU} AND g.icsap = 'Sim'")
    N["pctObitoNao"] = um(f"SELECT 100.0 * count_if(j.obito = 'Sim') / count(*) {GRAU} AND g.icsap = 'Não'")
    N["pctUtiNao"] = um(f"SELECT 100.0 * count_if(j.uti = 'Sim') / count(*) {GRAU} AND g.icsap = 'Não'")
    N["hipertensao"] = um(f"SELECT count(*) {ICS} AND g.grupo_icsap LIKE '09%'")
    N["bronquioliteTodas"] = um(f"SELECT count(*) {ICS} AND g.categoria_cod = 'J21'")
    N["pulmonarN"] = um(f"SELECT count(*) {ICS} AND g.grupo_icsap LIKE '08%'")
    N["taxaAnoVinteTres"] = N["icsapVinteTres"] * 100000.0 / N["populacao"]
    N["taxaAnoVinteQuatro"] = N["icsapVinteQuatro"] * 100000.0 / N["populacao"]
    chaves = {("Sao Carlos", "2023"): "ripsaScVinteTres", ("Sao Carlos", "2024"): "ripsaScVinteQuatro",
              ("Sao Paulo", "2023"): "ripsaSpVinteTres", ("Sao Paulo", "2024"): "ripsaSpVinteQuatro",
              ("Brasil", "2023"): "ripsaBrVinteTres", ("Brasil", "2024"): "ripsaBrVinteQuatro"}
    contagens = {"ripsaScVinteTres": "ripsaScNVinteTres", "ripsaScVinteQuatro": "ripsaScNVinteQuatro"}
    with (RAIZ / "notebook/dados/referencia/ripsa_mgdi_ms_qu3_agregado.csv").open(encoding="utf-8") as arq:
        for linha in csv.DictReader(arq):
            chave = chaves.get((linha["geografia"], linha["ano"]))
            if chave:
                N[chave] = float(linha["taxa_por_100mil"])
                if chave in contagens:
                    N[contagens[chave]] = float(linha["icsap"])
    N["ripsaDifVinteTres"] = N["ripsaScNVinteTres"] - N["icsapVinteTres"]
    N["ripsaDifVinteQuatro"] = N["ripsaScNVinteQuatro"] - N["icsapVinteQuatro"]
    N["siaIgnoradoFato"] = um("SELECT count(*) FROM fato_producao_ambulatorial WHERE sk_localidade_residencia = 0")
    N["checagensInfo"] = um("SELECT count(*) FROM validacao WHERE ok IS NULL")
    N["icsapPctSemPartos"] = um(f"SELECT 100.0 * count_if(g.icsap = 'Sim') / count_if(g.capitulo_num <> 15) {RES}")
    N["pctAVCnaoEspTodos"] = um(f"SELECT 100.0 * count_if(g.categoria_cod = 'I64') / count(*) {RES} AND g.categoria_cod BETWEEN 'I60' AND 'I64'")
    IC = f"{ICS} AND d.ano = 2024 AND p.ciclo_vida = 'Idoso' AND g.categoria_cod = 'I50'"
    N["medianaICH"] = um(f"SELECT median(f.dias_permanencia) {IC} AND p.sexo = 'M'")
    N["medianaICM"] = um(f"SELECT median(f.dias_permanencia) {IC} AND p.sexo = 'F'")
    N["maxICH"] = um(f"SELECT max(f.dias_permanencia) {IC} AND p.sexo = 'M'")
    N["asmaCriancas"] = um(f"SELECT count(*) {ICS} AND p.faixa_etaria = '00-04' AND g.categoria_cod = 'J45'")
    N["gastroCriancas"] = um(f"SELECT count(*) {ICS} AND p.faixa_etaria = '00-04' AND g.categoria_cod = 'A09'")
    N["atrasadasMarco"] = um(f"""SELECT count(*) FROM read_parquet('{DB.parent}/staging_tp2/sih_rd_202503.parquet')
        WHERE IDENT <> '5' AND MUNIC_RES = '354890' AND DT_INTER LIKE '2024%'""")
    return N
