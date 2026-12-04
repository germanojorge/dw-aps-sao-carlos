"""Gera a apresentação do TP2 (pitch + material de apoio) no estilo cobalto do TP1.

Uso: python apresentacao/tp2/build_tp2.py   (DW em notebook/dados/dw_aps_sao_carlos_tp2.duckdb ou em DW_TP2_DB)
Saída: apresentacao/tp2/apresentacao_tp2.html (um arquivo só; figuras embutidas)

Reaproveita do TP1 (apresentacao/gerador): viewport-base.css, base.css, tema_cobalto.css, deck.js, ícones e o
contorno de São Carlos. Só o conteúdo (slides_tp2.html), os componentes novos (tp2.css) e os gráficos são do TP2.
Números ({{N:...}}) e gráficos ({{G:...}}) vêm do DW; o SQL ({{SQL:...}}) é lido de sql/consultas.
"""
import base64
import html
import json
import math
import textwrap
import numbers
import os
import re
import sys
from pathlib import Path

import duckdb
import pandas as pd

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
TP1 = RAIZ / "apresentacao" / "gerador"
DB = Path(os.environ.get("DW_TP2_DB", RAIZ / "notebook" / "dados" / "dw_aps_sao_carlos_tp2.duckdb"))
sys.path[:0] = [str(AQUI), str(RAIZ / "relatorio" / "tp2")]
sys.dont_write_bytecode = True
import graficos_tp2  # noqa: E402
from numeros_dw import calcular  # noqa: E402

PARTES = [("Contexto", "Ivan Sardon"), ("Dados", "Vinícius Morotti"), ("Resultados", "Germano Jorge"),
          ("Decisão", "Matheus Rodrigues")]

# ---------------------------------------------------------------- números
N = calcular(DB)
if N["checagensFalha"]:
    sys.exit("a validação do DW tem falhas: corrija antes de gerar os slides")
N["icsapPorDia"] = round((N["icsapVinteTres"] + N["icsapVinteQuatro"]) / 731)
N["pctAVCnaoEsp0"] = round(N["pctAVCnaoEsp"])
N["pctBairro0"] = round(N["pctBairro"])
N["icsapTotal"] = N["icsapVinteTres"] + N["icsapVinteQuatro"]
N["razaoUti"] = round(N["pctUtiIcsap"] / N["pctUtiNao"], 1)
N["razaoObito"] = round(N["pctObitoIcsap"] / N["pctObitoNao"], 1)
N["razaoDias"] = round(N["medianaIcsap"] / N["medianaNao"], 1)
N["valorMedioIcsap0"] = round(N["valorMedioIcsap"])
N["valorMedioNao0"] = round(N["valorMedioNao"])
N["difCustoPct"] = round(100 * (N["valorMedioIcsap"] / N["valorMedioNao"] - 1))


def br(v):
    if abs(v - round(v)) < 1e-9:
        return f"{int(round(v)):,}".replace(",", ".")
    return f"{v:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".")


# ---------------------------------------------------------------- peças reaproveitadas do TP1
def icone(nome):
    svg = (TP1 / "icones" / f"{nome}.svg").read_text()
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.S).strip()
    fim = svg.index(">") + 1
    raiz = re.sub(r'\s(class|width|height)="[^"]*"', "", svg[:fim])
    return raiz.replace("<svg", f'<svg class="ic ic-{nome}"', 1) + svg[fim:]


def mapa():
    lat0 = math.radians(-22.0)
    anel = json.loads((TP1 / "dados" / "sao_carlos_ibge.geojson").read_text())["features"][0]["geometry"]["coordinates"][0]
    xs = [lon * math.cos(lat0) for lon, _ in anel]
    ys = [-lat for _, lat in anel]
    esc = 1000 / (max(xs) - min(xs))
    d = "M" + " L".join(f"{(x - min(xs)) * esc:.1f},{(y - min(ys)) * esc:.1f}" for x, y in zip(xs, ys)) + "Z"
    return f'<svg class="mapa" viewBox="0 0 1000 {(max(ys) - min(ys)) * esc:.0f}"><path class="mun" d="{d}"/></svg>'


def glitch():
    larg = [120, 96, 72, 48, 24, 108, 60]
    r = "".join(f'<rect x="{120 - larg[i % 7] * (0.5 if i % 5 == 0 else 1):.0f}" y="{i * 20}" '
                f'width="{larg[i % 7] * (0.5 if i % 5 == 0 else 1):.0f}" height="{6 if i % 3 else 12}"/>' for i in range(42))
    return f'<svg class="glitch" viewBox="0 0 120 840">{r}</svg>'


# ---------------------------------------------------------------- material de apoio
FIGS = {p.stem: p for d in ("esquemas/tp2", "esquemas/c4", "relatorio/tp2/figuras") for p in (RAIZ / d).glob("*.png")}


def imagem(nome):
    b64 = base64.b64encode(FIGS[nome].read_bytes()).decode()
    return f'<div class="fig"><img alt="{nome}" src="data:image/png;base64,{b64}"></div>'


def imagens(lista):
    """Várias figuras em grade (2 colunas), para os níveis de um drill-down."""
    cel = "".join(f'<img alt="{n}" src="data:image/png;base64,{base64.b64encode(FIGS[n].read_bytes()).decode()}">'
                  for n in lista.split(","))
    return f'<div class="fig grade">{cel}</div>'


def constelacao():
    """Constelação do TP2 a partir das FKs do DW: fatos no meio, dimensões em cima e embaixo; conformes em destaque."""
    fks = con.execute("""SELECT DISTINCT table_name, referenced_table FROM duckdb_constraints()
                           WHERE constraint_type = 'FOREIGN KEY'""").fetchall()
    uso = {}
    for f, d in fks:
        uso.setdefault(d, set()).add(f)
    F = {"fato_equipe_ativa_mensal": (330, 400), "fato_producao_ambulatorial": (880, 400), "fato_internacao": (1440, 400)}
    D = {"dim_equipe": (180, 90), "dim_mes": (560, 90), "dim_estabelecimento": (960, 90), "dim_data": (1340, 90),
         "dim_junk_internacao": (1620, 90), "dim_cbo": (200, 720), "dim_procedimento": (560, 720),
         "dim_perfil_paciente": (960, 720), "dim_localidade": (1330, 720), "dim_diagnostico": (1650, 720)}
    conformes = {d for d, fs in uso.items() if len(fs) > 1} | {"dim_data", "dim_mes"}
    s, k = "", 0
    for f, d in sorted(fks):
        (fx, fy), (x, y) = F[f], D[d]
        s += f'<line class="cs-line" x1="{fx}" y1="{fy}" x2="{x}" y2="{y}" style="--i:{k}"/>'
        k += 1
    for d, (x, y) in D.items():
        w = 14 * len(d) + 40
        s += (f'<g class="cs-dim{" shared" if d in conformes else ""}"><rect class="fundo" x="{x - w / 2:.0f}" y="{y - 30}" '
              f'width="{w}" height="60" rx="30"/><rect x="{x - w / 2:.0f}" y="{y - 30}" width="{w}" height="60" rx="30"/>'
              f'<text x="{x}" y="{y + 9}">{d}</text></g>')
    for f, (fx, fy) in F.items():
        w = 15 * len(f) + 56
        s += (f'<g class="cs-fact"><rect x="{fx - w / 2:.0f}" y="{fy - 42}" width="{w}" height="84" rx="8"/>'
              f'<text x="{fx}" y="{fy + 10}">{f}</text></g>')
    return f'<svg class="constelacao" viewBox="0 0 1800 810">{s}</svg>'


KW = r"\b(WITH|SELECT|FROM|JOIN|LEFT|FULL|CROSS|ON|USING|WHERE|AND|OR|NOT|IN|GROUP BY|ORDER BY|ROLLUP|PIVOT|USING|AS|" \
     r"CASE|WHEN|THEN|ELSE|END|LIMIT|OVER|PARTITION BY|FILTER|COALESCE|SUM|COUNT|ROUND|GROUPING|DESC|NULLS LAST|LEAST|ALL)\b"
con = duckdb.connect(str(DB), read_only=True)


def sql_slide(arg):
    arquivo, titulo = arg.split("|")
    sql = (RAIZ / "sql" / "consultas" / f"{arquivo}.sql").read_text(encoding="utf-8").strip()
    df = con.sql(sql).df()
    linhas = []
    for l in html.escape(sql).splitlines():
        if l.lstrip().startswith("--"):
            linhas.append(f'<span class="cm">{l}</span>')
        else:
            linhas.append(re.sub(KW, r'<span class="kw">\1</span>', l))
    # linhas na tela: as longas quebram no painel (~96 caracteres por linha em 15px)
    n_linhas = sum(max(1, math.ceil(len(l) / 96)) for l in sql.splitlines())
    fs = 15 if n_linhas <= 36 else 13
    cols = list(df.columns)
    tab_fs = 16 if len(cols) <= 5 else 13 if len(cols) <= 8 else 11
    lim = 24 if n_linhas > 38 else 16   # tabela sozinha no slide cabe mais linhas
    cab = "".join(f"<th>{html.escape(str(c))}</th>" for c in cols)

    def cel(v, col=""):
        if col in ("ano", "mes", "trimestre") and isinstance(v, numbers.Number) and not math.isnan(float(v)):
            return f'<td class="n">{int(v)}</td>'
        if v is None or v is pd.NA or (isinstance(v, numbers.Number) and math.isnan(float(v))):
            return '<td class="n">·</td>'
        if isinstance(v, numbers.Number):
            return f'<td class="n">{br(float(v))}</td>'
        return f"<td>{html.escape(textwrap.shorten(str(v), 30, placeholder='…'))}</td>"
    corpo = "".join("<tr>" + "".join(cel(v, c) for v, c in zip(r, cols)) + "</tr>" for r in df.head(lim).itertuples(index=False))
    mais = f'<div class="mais">… mais {len(df) - lim} linhas (resultado completo no notebook)</div>' if len(df) > lim else ""
    notas = f'{html.escape(titulo)}: SQL executado no DuckDB e resultado em tabela ({len(df)} linhas).'
    pre = f'<pre>{chr(10).join(linhas)}</pre>'
    tabela = f'<div class="tabw" style="--tabfs:{tab_fs}px"><table><tr>{cab}</tr>{corpo}</table>{mais}</div>'
    if n_linhas > 38:   # SQL longo: um slide só para o SQL (duas colunas) e outro para a tabela
        return (f'<section class="slide s-sql" data-part="5" data-notes="{notas}">\n<h2 class="h-s">{html.escape(titulo)} · SQL</h2>'
                f'<div class="sqlw largo" style="--sqlfs:14px">{pre}</div>\n</section>\n'
                f'<section class="slide s-sql" data-part="5" data-notes="{notas}">\n<h2 class="h-s">{html.escape(titulo)} · resultado</h2>'
                f'{tabela.replace("tabw", "tabw largo", 1)}\n</section>')
    return (f'<section class="slide s-sql" data-part="5" data-notes="{notas}">\n<h2 class="h-s">{html.escape(titulo)}</h2>'
            f'<div class="sqlw" style="--sqlfs:{fs}px">{pre}</div>{tabela}\n</section>')


# ---------------------------------------------------------------- montagem
GRAF = graficos_tp2.todos(DB)


def expandir(texto):
    def sub(m):
        tipo, arg = m.group(1), m.group(2)
        if tipo == "N":
            return br(float(N[arg]))
        if tipo == "G":
            return GRAF[arg]
        if tipo == "ICON":
            return icone(arg)
        if tipo == "IMG":
            return imagem(arg)
        if tipo == "IMGS":
            return imagens(arg)
        if tipo == "SQL":
            return sql_slide(arg)
        return {"MAPA": mapa, "GLITCH": glitch, "CONST": constelacao}[tipo]()
    return re.sub(r"\{\{(\w+)(?::([^}]+))?\}\}", sub, texto)


slides = expandir(re.sub(r"<!--.*?-->\n?", "", (AQUI / "slides_tp2.html").read_text(encoding="utf-8"), flags=re.S))
faltando = re.findall(r"\{\{[^}]+\}\}", slides)
if faltando:
    sys.exit(f"marcadores não resolvidos: {faltando[:5]}")

js = (TP1 / "deck.js").read_text()
i, j = js.index("const PARTES = ["), js.index("];", js.index("const PARTES = [")) + 2
js = js[:i] + "const PARTES = " + json.dumps([{"titulo": t, "pessoa": p} for t, p in PARTES], ensure_ascii=False) + ";" + js[j:]
js = js.replace("PARTES.map(p => p.pessoa)", "PARTES.filter(p => p.pessoa).map(p => p.pessoa)")

css = "\n".join((TP1 / f).read_text() for f in ("viewport-base.css", "base.css", "tema_cobalto.css")) + \
      (AQUI / "tp2.css").read_text()
fontes = ("https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400"
          "&family=Hanken+Grotesk:wght@400;500;600&family=DM+Mono:wght@400;500&display=swap")
saida = AQUI / "apresentacao_tp2.html"
saida.write_text(f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Internações sensíveis à atenção primária em São Carlos (SCC0245, TP2)</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="{fontes}" rel="stylesheet">
<style>
{css}
</style>
</head>
<body data-tema="cobalto">
<div class="deck-viewport">
<main class="deck-stage" id="deckStage">
{slides}
</main>
</div>
<div class="progress" id="progress"></div>
<aside class="notes" id="notes" aria-live="polite"></aside>
<div class="edit-hotzone"></div>
<button class="edit-toggle" id="editToggle" title="Modo de edição (E)">✎</button>
<script>
{js}
</script>
</body>
</html>
""", encoding="utf-8")
print(f"ok: {saida.relative_to(RAIZ)} · {slides.count('class=\"slide ')} slides · {saida.stat().st_size // 1024} KB")
