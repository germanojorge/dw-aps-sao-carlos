"""Diagramas do TP2 (estrelas, constelação e TP1 × TP2), na notação do TP1: PK, FK, DD (dimensão degenerada), M (medida).

As colunas vêm do catálogo do DW (não são digitadas), então o desenho não diverge do banco.
Uso: python esquemas/tp2/gen_tp2.py   (DW em notebook/dados/dw_aps_sao_carlos_tp2.duckdb ou em DW_TP2_DB; precisa do graphviz)
"""
import os
import subprocess
from pathlib import Path

import duckdb

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
DB = Path(os.environ.get("DW_TP2_DB", RAIZ / "notebook" / "dados" / "dw_aps_sao_carlos_tp2.duckdb"))
con = duckdb.connect(str(DB), read_only=True)
cols = lambda t: [r[0] for r in con.execute(
    "SELECT column_name FROM duckdb_columns() WHERE table_name = ? ORDER BY column_index", [t]).fetchall()]
fks = {}   # (fato, coluna) -> dimensão
for t, c, ref in con.execute("""SELECT table_name, unnest(constraint_column_names), referenced_table
                                FROM duckdb_constraints() WHERE constraint_type = 'FOREIGN KEY'""").fetchall():
    fks[(t, c)] = ref

FATOS = {
    "fato_equipe_ativa_mensal": "fato sem fato · grão: equipe ativa × estabelecimento × mês",
    "fato_internacao": "grão: uma internação (AIH)",
    "fato_producao_ambulatorial": "grão: estab. × proced. × mês × perfil × residência × CBO",
}
DD = {"id_internacao"}
PAPEL = {"sk_data_internacao": "internação", "sk_data_saida": "saída", "sk_localidade_residencia": "residência"}
COMPARTILHADAS = {"dim_estabelecimento", "dim_procedimento", "dim_perfil_paciente", "dim_localidade",
                  "dim_data", "dim_mes"}

def row(tag, nome, bg="white"):
    t = f'<FONT POINT-SIZE="9" COLOR="#555555">{tag}</FONT>  ' if tag else '<FONT POINT-SIZE="9" COLOR="white">XX</FONT>  '
    return f'<TR><TD ALIGN="LEFT" BGCOLOR="{bg}">{t}{nome}</TD></TR>'

def dim_node(n, borda=1, cor="#2f5597"):
    c = cols(n)
    linhas = [row("PK", f"<B>{c[0]}</B>", "#eef3fb")] + [row("", a) for a in c[1:]]
    return (f'"{n}" [label=<<TABLE BORDER="{borda}" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" COLOR="{cor}">'
            f'<TR><TD BGCOLOR="#2f5597"><FONT COLOR="white"><B>{n}</B></FONT></TD></TR>{"".join(linhas)}</TABLE>>];')

def fact_node(n):
    linhas = []
    for c in cols(n):
        if (n, c) in fks:
            linhas.append(row("FK", c, "#fff4e5"))
        elif c in DD:
            linhas.append(row("PK, DD", c, "#f3f3f3"))
        else:
            linhas.append(row("M", c))
    if not any("M" in l and "FK" not in l for l in linhas if ">M<" in l):
        linhas.append(row("", "<I>(sem medidas: COUNT)</I>")) if n == "fato_equipe_ativa_mensal" else None
    inner = f'<TABLE BORDER="0" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3">{"".join(linhas)}</TABLE>'
    return (f'"{n}" [label=<<TABLE BORDER="2" CELLBORDER="0" CELLSPACING="0" CELLPADDING="0" COLOR="#c55a11">'
            f'<TR><TD BGCOLOR="#c55a11" CELLPADDING="3"><FONT COLOR="white"><B>{n}</B></FONT></TD></TR>'
            f'<TR><TD CELLPADDING="3"><FONT POINT-SIZE="9"><I>{FATOS[n]}</I></FONT></TD></TR>'
            f'<TR><TD ALIGN="LEFT">{inner}</TD></TR></TABLE>>];')

HEAD = ('graph G { graph [fontname="DejaVu Sans", bgcolor="white", overlap=false, splines=true, sep="+18"]; '
        'node [shape=plaintext, fontname="DejaVu Sans", fontsize=11]; edge [color="#555555", penwidth=1.3, fontname="DejaVu Sans"];')

def render(nome, corpo, motor):
    (AQUI / f"{nome}.dot").write_text(HEAD + corpo + "}", encoding="utf-8")
    for fmt in ("png", "svg"):
        args = [motor, f"-T{fmt}", str(AQUI / f"{nome}.dot"), "-o", str(AQUI / f"{nome}.{fmt}")]
        if fmt == "png":
            args.insert(1, "-Gdpi=170")
        subprocess.run(args, check=True)

def arestas(fato):
    out = []
    for c in cols(fato):
        if (fato, c) in fks:
            lab = f' [label="{PAPEL[c]}", fontsize=9]' if c in PAPEL else ""
            out.append(f'"{fato}" -- "{fks[(fato, c)]}"{lab};')
    return out

def estrela(nome, fato, titulo):
    """Fato no centro, metade das dimensões à esquerda e metade à direita (dot, da esquerda para a direita)."""
    ligs = [(c, fks[(fato, c)]) for c in cols(fato) if (fato, c) in fks]
    dims = list(dict.fromkeys(d for _, d in ligs))
    esq = set(dims[: (len(dims) + 1) // 2])
    corpo = ('graph [rankdir=LR, nodesep=0.35, ranksep=1.0]; '
             f'label=<<B>{titulo}</B>>; labelloc=t; fontsize=16;' + fact_node(fato))
    corpo += "".join(dim_node(d) for d in dims)
    for c, d in ligs:
        lab = f'label="{PAPEL[c]}", fontsize=9, ' if c in PAPEL else ""
        # aresta "de trás para frente" põe a dimensão à esquerda do fato
        corpo += (f'"{d}" -- "{fato}" [{lab}];' if d in esq else f'"{fato}" -- "{d}" [{lab}];')
    render(nome, corpo, "dot")


estrela("estrela_1_equipe", "fato_equipe_ativa_mensal", "Esquema estrela 1 – Equipes ativas da APS (CNES)")
estrela("estrela_2_internacao", "fato_internacao", "Esquema estrela 2 – Internações hospitalares (SIH-SUS)")
estrela("estrela_3_producao", "fato_producao_ambulatorial", "Esquema estrela 3 – Produção ambulatorial (SIA-SUS)")

corpo = ('label=<<B>Constelação de fatos – Atenção primária em São Carlos (TP2)</B><BR/>'
         '<FONT POINT-SIZE="10">dimensões compartilhadas com borda grossa; dim_mes é derivada de dim_data (conformes por ano e mês)</FONT>>; '
         'labelloc=t; fontsize=16; rankdir=LR; nodesep=0.3; ranksep=1.3;')
dims = sorted({d for (f, _), d in fks.items() if f in FATOS})
corpo += "".join(fact_node(f) for f in FATOS)
corpo += "".join(dim_node(d, 3, "#1f3864") if d in COMPARTILHADAS else dim_node(d) for d in dims)
# dimensões usadas por um só fato ficam à esquerda; as compartilhadas, à direita (dot da esquerda para a direita)
uso = {d: {f for (f, _), dd in fks.items() if dd == d and f in FATOS} for d in dims}
for f in FATOS:
    for c in cols(f):
        if (f, c) in fks:
            d = fks[(f, c)]
            lab = f'label="{PAPEL[c]}", fontsize=9, ' if c in PAPEL else ""
            corpo += (f'"{d}" -- "{f}" [{lab}];' if len(uso[d]) == 1 else f'"{f}" -- "{d}" [{lab}];')
corpo += '"dim_data" -- "dim_mes" [style=dashed, color="#2f5597", label="deriva (rollup)", fontsize=9, constraint=false];'
render("constelacao", corpo, "dot")

# ---------- TP1 × TP2: só os nomes das tabelas, com o que mudou destacado ----------
TP1 = {"fato_equipe": ["dim_tempo", "dim_estabelecimento", "dim_tipo_equipe"],
       "fato_internacao": ["dim_tempo", "dim_estabelecimento", "dim_procedimento", "dim_diagnostico",
                           "dim_perfil_paciente", "dim_localidade", "dim_junk_internacao"],
       "fato_producao_ambulatorial": ["dim_tempo", "dim_estabelecimento", "dim_procedimento", "dim_perfil_paciente",
                                      "dim_localidade", "dim_cbo"]}
TP2 = {f: sorted({fks[(f, c)] for c in cols(f) if (f, c) in fks}) for f in FATOS}
REMOV, NOVAS = {"dim_tempo", "dim_tipo_equipe"}, {"dim_data", "dim_mes", "dim_equipe"}
AMPLIADAS = {"dim_localidade": "grão: bairro", "dim_perfil_paciente": "grão: idade em anos",
             "dim_diagnostico": "+ nomes e hierarquia CID-10", "dim_procedimento": "+ nomes SIGTAP",
             "dim_cbo": "+ hierarquia CBO 2002", "dim_estabelecimento": "+ 8 atributos"}

def caixa(id_, nome, tipo, nota=""):
    cor = {"fato": "#c55a11", "rem": "#b4b4b4", "nova": "#1b7f3b", "amp": "#2f5597", "igual": "#7f7f7f"}[tipo]
    texto = f"<B>{nome}</B>" + (f'<BR/><FONT POINT-SIZE="9">{nota}</FONT>' if nota else "")
    estilo = ' style="dashed"' if tipo == "rem" else ""
    return (f'"{id_}" [shape=box{estilo}, style="rounded{",dashed" if tipo == "rem" else ""}", color="{cor}", '
            f'penwidth=2, fontcolor="{cor if tipo != "fato" else "#c55a11"}", label=<{texto}>];')

def painel(sufixo, modelo, titulo):
    s = f'subgraph cluster_{sufixo} {{ label=<<B>{titulo}</B>>; fontsize=15; color="#cccccc"; '
    for f, ds in modelo.items():
        s += caixa(f + sufixo, f, "fato", "")
        for d in ds:
            tipo = ("rem" if d in REMOV else "nova" if d in NOVAS else "amp" if d in AMPLIADAS and sufixo == "2" else "igual")
            nota = "removida" if tipo == "rem" else ("nova" if tipo == "nova" else AMPLIADAS.get(d, "") if sufixo == "2" else "")
            s += caixa(d + sufixo, d, tipo, nota)
    s += "}"
    for f, ds in modelo.items():
        s += "".join(f'"{f}{sufixo}" -> "{d}{sufixo}" [arrowhead=none];' for d in ds)
    return s

nomes = {"fato_equipe": "fato_equipe_ativa_mensal"}
TP2_renomeado = TP2
corpo = ('digraph G { graph [fontname="DejaVu Sans", rankdir=LR, newrank=true, nodesep=0.25, ranksep=1.2, '
         'label=<<B>Constelação: TP1 × TP2</B><BR/><FONT POINT-SIZE="10">verde = nova; tracejado = removida; '
         'azul = ampliada; fato_equipe foi renomeado para fato_equipe_ativa_mensal</FONT>>, labelloc=t, fontsize=17]; '
         'node [fontname="DejaVu Sans", fontsize=11]; edge [color="#888888"];')
corpo += painel("2", TP2_renomeado, "TP2 (corrigido)") + painel("1", TP1, "TP1 (entregue)") + "}"   # o dot empilha na ordem inversa
(AQUI / "constelacao_antes_depois.dot").write_text(corpo, encoding="utf-8")
for fmt in ("png", "svg"):
    args = ["dot", f"-T{fmt}", str(AQUI / "constelacao_antes_depois.dot"), "-o", str(AQUI / f"constelacao_antes_depois.{fmt}")]
    if fmt == "png":
        args.insert(1, "-Gdpi=170")
    subprocess.run(args, check=True)
print("ok:", sorted(p.name for p in AQUI.glob("*.png")))
