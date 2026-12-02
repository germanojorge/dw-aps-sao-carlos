r"""Monta e compila o relatório do TP2 (LaTeX, template do ICMC reaproveitado do TP1).

Uso: python relatorio/tp2/montar.py      (DW em notebook/dados/dw_aps_sao_carlos_tp2.duckdb ou em DW_TP2_DB)
- numeros.tex: todo número citado no texto sai de uma consulta ao DW (nada digitado à mão).
- integrantes.local.tex (fora do git): linhas "Nome & nº USP \\ \hline". Sem ele, a capa sai com [Nº USP].
- Confere o limite de 7 páginas do corpo (sem capa, índice e apêndice) e falha se passar.
"""
import ast
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
LATEX = AQUI / "latex"
FIG = LATEX / "figuras"
DB = Path(os.environ.get("DW_TP2_DB", RAIZ / "notebook" / "dados" / "dw_aps_sao_carlos_tp2.duckdb"))
TP1 = RAIZ / "notebook" / "dados" / "dw_aps_sao_carlos.duckdb"

# ---------- preâmbulo do TP1 (faixa, cabeçalho, rodapé, fontes) ----------
fonte_tp1 = (RAIZ / "relatorio" / "gerador" / "gerar_latex.py").read_text(encoding="utf-8")
PREAMBULO = next(ast.literal_eval(n.value) for n in ast.parse(fonte_tp1).body
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "PREAMBULO")
PREAMBULO += r"""
\usepackage{caption,float}
\captionsetup{font={small,it},labelfont={small,it,bf},justification=centering}
\addto\captionsbrazil{\renewcommand{\figurename}{Figura}\renewcommand{\tablename}{Tabela}}
\newcommand{\fig}[1]{Figura~\ref{#1}}
\newcommand{\tab}[1]{Tabela~\ref{#1}}
\newcommand{\figura}[3][0.9]{\begin{figure}[!htbp]\centering\includegraphics[width=#1\linewidth]{figuras/#2}\caption{#3}\label{fig:#2}\end{figure}}
\newcommand{\figuraalt}[3][0.95]{\begin{figure}[!htbp]\centering\includegraphics[width=\linewidth,height=#1\textheight,keepaspectratio]{figuras/#2}\caption{#3}\label{fig:#2}\end{figure}}
"""

# ---------- números (consultas ao DW) ----------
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
if N["checagensFalha"]:
    sys.exit(f"a validação do DW tem {N['checagensFalha']} falha(s): corrija antes de gerar o relatório")

def br(v):
    """Inteiro com ponto de milhar; fração com uma casa e vírgula decimal."""
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}".replace(",", ".")
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")
LATEX.mkdir(exist_ok=True)
(LATEX / "numeros.tex").write_text("% gerado por montar.py a partir do DW: não editar\n" +
    "".join(rf"\newcommand{{\N{k}}}{{{br(float(v))}}}" + "\n" for k, v in N.items()), encoding="utf-8")

# ---------- figuras ----------
FIG.mkdir(exist_ok=True)
for arq in ("faixa.png", "header.png"):
    shutil.copy(RAIZ / "relatorio" / "gerador" / arq, FIG / arq)
for p in list((AQUI / "figuras").glob("*.png")) + list((RAIZ / "esquemas" / "c4").glob("*.png")) + \
         list((RAIZ / "esquemas" / "tp2").glob("*.png")):
    shutil.copy(p, FIG / p.name)

# ---------- capa ----------
local = AQUI / "integrantes.local.tex"
INTEGRANTES = local.read_text(encoding="utf-8") if local.exists() else "\n".join(
    rf"{n} & [Nº USP] \\ \hline" for n in ["Ivan Sardon Medina", "Vinícius Morotti", "Germano Antonio Zani Jorge",
                                           "Matheus Rodrigues"])
CAPA = r"""\begin{titlepage}\thispagestyle{capa}\centering\setstretch{1.1}
\vspace*{10pt}
{\bfseries Departamento de Ciências de Computação – SCC\\
Instituto de Ciências Matemáticas e de Computação – ICMC\\
Universidade de São Paulo – USP\\
Disciplina SCC0245 – Processamento Analítico de Dados\\[10pt]
Docente Responsável: Profa. Cristina Dutra de Aguiar\par}
\vspace{60pt}
{\bfseries\fontsize{13}{16}\selectfont Trabalho Prático 2 – Relatório\par}\vspace{10pt}
{\color{azul}\bfseries\fontsize{18}{22}\selectfont Data Warehouse para Análise da Cobertura da\\ Atenção Primária à Saúde em São Carlos\par}\vspace{8pt}
{\itshape Implementação, consultas analíticas e correções do Trabalho Prático 1\par}
\vspace{60pt}
{\arrayrulecolor{gray}\renewcommand{\arraystretch}{1.5}
\begin{tabular}{|p{0.62\linewidth}|p{0.22\linewidth}|}\hline
\rowcolor[HTML]{E8EDF5}\textbf{Integrante} & \textbf{Nº USP} \\ \hline
""" + INTEGRANTES + r"""
\end{tabular}\par}
\vfill
São Carlos, dezembro de 2026\par
\vspace{30pt}
\end{titlepage}
"""
doc = (PREAMBULO + "\\input{numeros}\n\\begin{document}\n" + CAPA +
       "\\setcounter{page}{2}\\tableofcontents\\clearpage\n\\setcounter{page}{1}\n" +
       (AQUI / "corpo.tex").read_text(encoding="utf-8") +
       "\n\\label{fim-do-corpo}\\clearpage\n" + (AQUI / "apendice.tex").read_text(encoding="utf-8") + "\n\\end{document}\n")
(LATEX / "relatorio_tp2.tex").write_text(doc, encoding="utf-8")
r = subprocess.run(["tectonic", "-X", "compile", "--keep-logs", "--keep-intermediates", "relatorio_tp2.tex"], cwd=LATEX,
                   capture_output=True, text=True)
if r.returncode:
    print(r.stdout[-3000:], r.stderr[-3000:]); sys.exit("falha na compilação")
aux = (LATEX / "relatorio_tp2.aux").read_text(encoding="utf-8")
pag = int(re.search(r"\\newlabel\{fim-do-corpo\}\{\{[^}]*\}\{(\d+)\}", aux).group(1))
shutil.copy(LATEX / "relatorio_tp2.pdf", AQUI / "relatorio_tp2_dw_aps_sao_carlos.pdf")
print(f"corpo: {pag} página(s) (limite 7) -> {AQUI / 'relatorio_tp2_dw_aps_sao_carlos.pdf'}")
if pag > 7:
    sys.exit("passou do limite de 7 páginas")
