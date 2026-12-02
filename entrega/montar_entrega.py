"""Monta a entrega do TP2: o PDF único (capa, índice, slides, scripts SQL) e o zip com os documentos.

Uso: python entrega/montar_entrega.py
Pré-requisitos: apresentacao/tp2/apresentacao_tp2.html (build_tp2.py) e o relatório em PDF (relatorio/tp2/montar.py);
tectonic, chromium e o puppeteer (o caminho é procurado no cache do npx; ou defina PUPPETEER).
Saídas (fora do git, porque a capa traz os nº USP):
  entrega/TP2_slides_e_scripts_sql.pdf
  entrega/Trabalho-2-germano_vinicius_ivan_matheus.zip
"""
import ast
import glob
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
BUILD = AQUI / "build"
SLIDES = BUILD / "figuras"
HTML = RAIZ / "apresentacao" / "tp2" / "apresentacao_tp2.html"
RELATORIO = RAIZ / "relatorio" / "tp2" / "relatorio_tp2_dw_aps_sao_carlos.pdf"
PDF = AQUI / "TP2_slides_e_scripts_sql.pdf"
ZIP = AQUI / "Trabalho-2-germano_vinicius_ivan_matheus.zip"

for f in (HTML, RELATORIO):
    if not f.exists():
        sys.exit(f"falta {f.relative_to(RAIZ)}: gere antes (build_tp2.py / montar.py)")

# ---------------------------------------------------------------- slides → JPEG
shutil.rmtree(BUILD, ignore_errors=True)
SLIDES.mkdir(parents=True)
pup = os.environ.get("PUPPETEER") or next(iter(sorted(glob.glob(os.path.expanduser("~/.npm/_npx/*/node_modules/puppeteer")))), None)
if not pup:
    sys.exit("puppeteer não encontrado: rode esquemas/c4/gerar.sh uma vez (instala via npx) ou defina PUPPETEER")
n = int(subprocess.run(["node", str(AQUI / "capturar_slides.cjs"), str(HTML), str(SLIDES), pup],
                       capture_output=True, text=True, check=True).stdout.strip())
print(f"{n} slides capturados")

# ---------------------------------------------------------------- SQL → LaTeX com realce
KW = ("WITH SELECT FROM JOIN LEFT FULL CROSS ON USING WHERE AND OR NOT IN IS NULL GROUP BY ORDER ROLLUP PIVOT AS CASE "
      "WHEN THEN ELSE END LIMIT OVER PARTITION FILTER DISTINCT INSERT INTO VALUES CREATE OR REPLACE TABLE VIEW MACRO "
      "DROP IF EXISTS PRIMARY KEY FOREIGN REFERENCES UNIQUE CHECK DEFAULT COMMENT QUALIFY UNION ALL BETWEEN COPY "
      "ATTACH DETACH READ_ONLY TEMP DESC ASC NULLS LAST FIRST INTEGER VARCHAR SMALLINT TINYINT BIGINT DECIMAL DOUBLE "
      "DATE BOOLEAN UNPIVOT").split()
KW_RE = re.compile(r"\b(" + "|".join(KW) + r")\b")
ESC = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#", "^": r"\^{}",
       "_": r"\_", "%": r"\%", "~": r"\~{}", "'": r"\textquotesingle{}", "-": "-{}", "<": r"\textless{}",
       ">": r"\textgreater{}", "|": r"\textbar{}", "`": r"\textasciigrave{}", '"': r"\textquotedbl{}"}


def esc(t):
    return "".join(ESC.get(c, c) for c in t).replace(" ", r"\ ")


def linha_sql(l):
    """Uma linha de SQL em LaTeX: comentário em cinza, strings em verde, palavras-chave em azul."""
    recuo = len(l) - len(l.lstrip(" "))
    l = l.lstrip(" ")
    cod, com = l, ""
    m = re.search(r"--", l)
    if m and l[:m.start()].count("'") % 2 == 0:
        cod, com = l[:m.start()], l[m.start():]
    partes = re.split(r"('(?:[^']|'')*')", cod)
    out = []
    for p in partes:
        if p.startswith("'") and p.endswith("'") and len(p) > 1:
            out.append(r"\sqlstr{" + esc(p) + "}")
        else:
            pedacos = KW_RE.split(p)
            out.append("".join(r"\sqlkw{" + esc(x) + "}" if KW_RE.fullmatch(x) else esc(x) for x in pedacos))
    if com:
        out.append(r"\sqlcom{" + esc(com) + "}")
    return rf"\sqlln{{{recuo}}}{{{''.join(out)}}}"


def bloco_sql(caminho):
    linhas = Path(caminho).read_text(encoding="utf-8").rstrip().splitlines()
    corpo = "\n".join(linha_sql(l) if l.strip() else r"\sqlvazio" for l in linhas)
    return r"\begin{sqlcodigo}" + "\n" + corpo + "\n" + r"\end{sqlcodigo}"


# ---------------------------------------------------------------- documento
fonte_tp1 = (RAIZ / "relatorio" / "gerador" / "gerar_latex.py").read_text(encoding="utf-8")
PREAMBULO = next(ast.literal_eval(n_.value) for n_ in ast.parse(fonte_tp1).body
                 if isinstance(n_, ast.Assign) and getattr(n_.targets[0], "id", "") == "PREAMBULO")
PREAMBULO += r"""
\newfontfamily\sqlfont{NotoSansMono}[Path=/usr/share/fonts/noto/,Extension=.ttf,UprightFont=*-Regular,BoldFont=*-Bold,Scale=0.86]
\definecolor{sqlazul}{HTML}{1F2BE0}\definecolor{sqlverde}{HTML}{1B7F3B}\definecolor{sqlcinza}{HTML}{7A7A7A}
\newcommand{\sqlkw}[1]{{\color{sqlazul}\bfseries #1}}
\newcommand{\sqlstr}[1]{{\color{sqlverde}#1}}
\newcommand{\sqlcom}[1]{{\color{sqlcinza}\itshape #1}}
\newcounter{sqln}
\newenvironment{sqlcodigo}{\par\setcounter{sqln}{0}\sqlfont\fontsize{7.6}{9.4}\selectfont\setlength{\parskip}{0pt}%
  \raggedright}{\par\medskip}
% cada linha: número cinza à esquerda; recuo original preservado; linhas longas quebram com recuo extra
\newcommand{\sqlln}[2]{\stepcounter{sqln}\par\noindent\hangindent=\dimexpr 2.6em+#1\fontcharwd\font`0+2em\relax
  \hangafter=1\makebox[2.6em][l]{\color{sqlcinza}\thesqln}\hspace*{#1\fontcharwd\font`0}#2}
\newcommand{\sqlvazio}{\stepcounter{sqln}\par\noindent\makebox[2.6em][l]{\color{sqlcinza}\thesqln}\strut}
\newcommand{\arquivo}[2]{\FloatBarrier\subsection*{#1}\addcontentsline{toc}{subsection}{#1}{\small #2\par}\smallskip}
"""
INTEGRANTES = (RAIZ / "relatorio" / "tp2" / "integrantes.local.tex")
INTEGRANTES = INTEGRANTES.read_text(encoding="utf-8") if INTEGRANTES.exists() else "\n".join(
    rf"{x} & [Nº USP] \\ \hline" for x in ["Ivan Sardon Medina", "Vinícius Morotti", "Germano Antonio Zani Jorge",
                                           "Matheus Rodrigues"])
CAPA = r"""\begin{titlepage}\thispagestyle{capa}\centering\setstretch{1.1}
\vspace*{10pt}
{\bfseries Departamento de Ciências de Computação – SCC\\
Instituto de Ciências Matemáticas e de Computação – ICMC\\
Universidade de São Paulo – USP\\
Disciplina SCC0245 – Processamento Analítico de Dados\\[10pt]
Docente Responsável: Profa. Cristina Dutra de Aguiar\par}
\vspace{60pt}
{\bfseries\fontsize{13}{16}\selectfont Trabalho Prático 2 – Slides e scripts SQL\par}\vspace{10pt}
{\color{azul}\bfseries\fontsize{18}{22}\selectfont Data Warehouse para Análise da Cobertura da\\ Atenção Primária à Saúde em São Carlos\par}\vspace{8pt}
{\itshape Slides da apresentação, scripts de criação e povoamento das tabelas e scripts das consultas\par}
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

partes = []
n_pitch = n - HTML.read_text(encoding="utf-8").count('data-part="5"')   # apoio = parte 5
# 1. slides, dois por página
partes.append(r"\section*{1. Slides da apresentação}\addcontentsline{toc}{section}{1. Slides da apresentação}" "\n"
              rf"Slides 1 a {n_pitch}: apresentação (pitch de 15 minutos). Slides {n_pitch + 1} a " + str(n) +
              r": material de apoio, com os esquemas, o pipeline e o SQL de cada consulta com o resultado em tabela."
              "\n\n")
imgs = sorted(SLIDES.glob("slide_*.jpg"))
for k, img in enumerate(imgs, 1):
    partes.append(r"\noindent\fbox{\includegraphics[width=\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax]{figuras/"
                  + img.name + r"}}\par\nopagebreak{\footnotesize\itshape Slide " + str(k) + r"}\par\medskip" "\n")
    if k % 2 == 0:
        partes.append(r"\clearpage" "\n")
partes.append(r"\clearpage")

# 2. criação e povoamento
DESC = {
    "01_criar_tabelas.sql": "Criação das 10 dimensões e 3 tabelas de fatos, com chaves primárias e estrangeiras e restrições.",
    "02_staging.sql": "Views sobre os arquivos extraídos, tabelas de códigos (ICSAP, tipos de equipe, faixas etárias) e "
                      "regras de integração (sexo, idade).",
    "03_povoar_dimensoes.sql": "Povoamento das dimensões, com o membro 0 (Não informado) em cada uma.",
    "04_povoar_fatos.sql": "Povoamento dos fatos, com as chaves artificiais obtidas por LEFT JOIN e COALESCE(sk, 0).",
    "05_validacao.sql": "Verificações da carga: comparação com o TP1, totais entre staging e fatos, regras entre tabelas.",
}
partes.append(r"\section*{2. Scripts de criação e povoamento das tabelas}"
              r"\addcontentsline{toc}{section}{2. Scripts de criação e povoamento das tabelas}" "\n"
              r"Executados em ordem por \texttt{etl/03\_carregar\_dw.py} no DuckDB. Os caminhos de arquivo são relativos a "
              r"\texttt{notebook/dados}." "\n")
for nome, d in DESC.items():
    partes.append(r"\arquivo{" + esc(f"sql/{nome}").replace(r"\ ", " ") + "}{" + d + "}\n" + bloco_sql(RAIZ / "sql" / nome))
partes.append(r"\clearpage")

# 3. consultas
TIT = {
    "c1": "Consulta 1: roll-up no tempo", "c2a": "Consulta 2, nível 1: drill-down no diagnóstico (grupo ICSAP)",
    "c2b": "Consulta 2, nível 2: drill-down no diagnóstico (categoria CID-10)",
    "c3a": "Consulta 3, nível 1: drill-down nos procedimentos (grupo)",
    "c3b": "Consulta 3, nível 2: drill-down nos procedimentos (subgrupo)",
    "c3c": "Consulta 3, nível 3: drill-down nos procedimentos (forma de organização)",
    "c3d": "Consulta 3, nível 4: drill-down nos procedimentos (procedimento)", "c4": "Consulta 4: slice and dice",
    "c5a": "Consulta 5, visão 1: pivot (doença × faixa etária)", "c5b": "Consulta 5, visão 2: pivot (faixa etária × doença)",
    "c6": "Consulta 6: drill-across", "c7": "Consulta 7: bairros de residência (extra)",
    "c8": "Consulta 8: slice de gravidade e custo",
}
partes.append(r"\section*{3. Scripts das consultas}\addcontentsline{toc}{section}{3. Scripts das consultas}" "\n"
              r"Cada arquivo de \texttt{sql/consultas} é uma consulta (ou um nível do drill-down). Os resultados em tabela "
              r"estão nos slides de apoio e no notebook \texttt{notebook/dw\_aps\_sao\_carlos\_tp2.ipynb}." "\n")
for arq in sorted((RAIZ / "sql" / "consultas").glob("c*.sql")):
    chave = arq.stem.split("_")[0]
    partes.append(r"\arquivo{" + TIT[chave] + "}{" + r"\texttt{" + esc(f"sql/consultas/{arq.name}").replace(r"\ ", " ")
                  + "}}\n" + bloco_sql(arq))

LATEX = BUILD
shutil.copy(RAIZ / "relatorio" / "gerador" / "faixa.png", SLIDES / "faixa.png")
shutil.copy(RAIZ / "relatorio" / "gerador" / "header.png", SLIDES / "header.png")
doc = (PREAMBULO + "\\begin{document}\n" + CAPA + "\\setcounter{page}{2}\\tableofcontents\\clearpage\n" +
       "\n".join(partes) + "\n\\end{document}\n")
(LATEX / "entrega_tp2.tex").write_text(doc, encoding="utf-8")
r = subprocess.run(["tectonic", "-X", "compile", "entrega_tp2.tex"], cwd=LATEX, capture_output=True, text=True)
if r.returncode:
    print(r.stdout[-3000:], r.stderr[-3000:])
    sys.exit("falha na compilação")
shutil.copy(LATEX / "entrega_tp2.pdf", PDF)
print("ok:", PDF.relative_to(RAIZ))

# ---------------------------------------------------------------- zip
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(PDF, f"Trabalho-2/{PDF.name}")
    z.write(RELATORIO, "Trabalho-2/relatorio_tp2_dw_aps_sao_carlos.pdf")
    z.write(HTML, "Trabalho-2/apresentacao_tp2.html")
print("ok:", ZIP.relative_to(RAIZ), f"({ZIP.stat().st_size // 1024} KB)")
