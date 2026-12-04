"""Gráficos SVG dos slides do TP2, no estilo cobalto (papel creme + azul-cobalto, uma cor só).

Cada gráfico usa o resultado de um arquivo de sql/consultas executado no DW: os números dos slides são os mesmos
do notebook e do relatório. Regras: um eixo y por gráfico (a Consulta 6 usa dois painéis com o mesmo eixo de tempo),
séries distinguidas por preenchimento (cheio × vazado), rótulos diretos e seletivos, texto em SVG (fonte do deck).
"""
import io
import re
import textwrap
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.ticker import FuncFormatter, MaxNLocator  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
INK, MUTE, FAINT, BG = "#1F2BE0", "#7279EC", "#C9CCF6", "#F0EBDE"
SEQ = LinearSegmentedColormap.from_list("cobalto", [BG, "#AEB3F3", "#5560E5", INK])
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

plt.rcParams.update({
    "svg.fonttype": "none", "svg.hashsalt": "tp2", "font.family": "DejaVu Sans", "font.size": 20,
    "axes.edgecolor": FAINT, "axes.labelcolor": INK, "axes.facecolor": "none", "figure.facecolor": "none",
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "axes.axisbelow": True,
    "grid.color": FAINT, "grid.linewidth": 0.8, "xtick.color": INK, "ytick.color": INK,
    "text.color": INK, "legend.frameon": False, "lines.linewidth": 3,
})


def br(v, casas=0):
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def consulta(con, arquivo):
    return con.sql((RAIZ / "sql" / "consultas" / arquivo).read_text(encoding="utf-8")).df()


def svg(fig, classe):
    """Figura → SVG inline: fundo transparente, fonte do deck, ids únicos por gráfico."""
    buf = io.StringIO()
    fig.savefig(buf, format="svg", transparent=True, bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    s = buf.getvalue()
    s = s[s.index("<svg"):]
    s = re.sub(r"font-family:\s*('[^']*'|[^;\"]*)", "font-family:'Hanken Grotesk', sans-serif", s)
    s = re.sub(r'\bid="([^"]+)"', rf'id="{classe}-\1"', s)
    s = re.sub(r"url\(#([^)]+)\)", rf"url(#{classe}-\1)", s)
    s = re.sub(r'xlink:href="#([^"]+)"', rf'xlink:href="#{classe}-\1"', s)
    s = re.sub(r'<svg ([^>]*?)width="[^"]+" height="[^"]+"', r'<svg \1', s, count=1)   # escala pelo CSS
    return s.replace("<svg ", f'<svg class="graf {classe}" ', 1)


def barras_h(ax, rotulos, valores, fmt=br, destaque=0):
    y = list(range(len(valores)))[::-1]
    cores = [INK if i < destaque else MUTE for i in range(len(valores))]
    ax.barh(y, valores, color=cores, height=0.68)
    ax.set_yticks(y, rotulos)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    for yi, v in zip(y, valores):
        ax.text(v, yi, "  " + fmt(v), va="center", fontsize=16)
    ax.xaxis.set_major_locator(MaxNLocator(4))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: br(v)))
    ax.margins(x=0.13)


def g_tempo(con):
    c1 = consulta(con, "c1_rollup_icsap_tempo.sql")
    mes = c1[c1.nivel == "mês"].reset_index(drop=True)
    tri = c1[c1.nivel == "trimestre"].set_index(["ano", "trimestre"])["internacoes_icsap"]
    anos = c1[c1.nivel == "ano"].set_index("ano")["internacoes_icsap"]
    x = range(len(mes))
    fig, ax = plt.subplots(figsize=(17, 6.2))
    ax.step(x, [tri[(a, t)] / 3 for a, t in zip(mes.ano, mes.trimestre)], where="mid", color=MUTE,
            linewidth=2, linestyle=(0, (5, 4)), label="média do trimestre")
    ax.plot(x, mes.internacoes_icsap, color=INK, marker="o", markersize=8, label="internações no mês")
    ax.set_ylim(0, mes.internacoes_icsap.max() * 1.3)
    ax.set_xticks(list(x), [f"{MESES[m - 1]}\n{a}" if m == 1 else MESES[m - 1] for a, m in zip(mes.ano, mes.mes)])
    ax.legend(loc="lower right", ncols=2, fontsize=16)
    for a, xm in [(2023, 5.5), (2024, 17.5)]:
        ax.text(xm, mes.internacoes_icsap.max() * 1.2, f"{a}: {br(anos[a])}", ha="center", fontsize=24)
    ax.axvline(11.5, color=FAINT, linewidth=1.5)
    return svg(fig, "g-tempo")


def g_causas(con):
    c = consulta(con, "c2a_drilldown_diagnostico_grupo.sql").head(8)
    fig, ax = plt.subplots(figsize=(11, 6.6))
    curto = {"Doenças cerebrovasculares": "AVC (cerebrovasculares)",
             "Doenças pulmonares": "Pulmonares (DPOC, bronquiolite)"}
    barras_h(ax, [curto.get(g[3:], g[3:]) for g in c.grupo_icsap], c.internacoes, destaque=3)
    ax.set_xlabel("internações sensíveis à APS, 2023 e 2024", fontsize=16)
    return svg(fig, "g-causas")


def g_idosos(con):
    c = consulta(con, "c4_slice_dice_idosos_2024.sql")
    ordem = list(dict.fromkeys(c.categoria_cod))[:6]
    nomes = dict(zip(c.categoria_cod, c.categoria))
    curto = {"I64": "AVC (tipo não especificado)", "I50": "Insuficiência cardíaca", "I20": "Angina",
             "N39": "Infecção urinária", "J44": "DPOC", "K92": "Hemorragia digestiva"}
    t = c.pivot(index="categoria_cod", columns="sexo", values="internacoes").fillna(0).loc[ordem]
    y = list(range(len(ordem)))[::-1]
    fig, ax = plt.subplots(figsize=(13, 6.6))
    for k, (sexo, rot) in enumerate([("Masculino", "homens"), ("Feminino", "mulheres")]):
        pos = [v + (0.5 - k) * 0.4 for v in y]
        estilo = dict(color=INK) if k == 0 else dict(color="none", edgecolor=INK, linewidth=2, hatch="///")
        ax.barh(pos, t[sexo], height=0.36, label=rot, **estilo)
        for p, v in zip(pos, t[sexo]):
            ax.text(v, p, "  " + br(v), va="center", fontsize=15)
    ax.set_yticks(y, [curto.get(k, textwrap.shorten(nomes[k], 30)) for k in ordem])
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower right", fontsize=17)
    ax.set_xlabel("internações sensíveis à APS de pessoas com 60 anos ou mais, 2024", fontsize=16)
    ax.margins(x=0.1)
    return svg(fig, "g-idosos")


def g_idade(con):
    c = consulta(con, "c5a_pivot_doenca_faixa.sql").set_index("doenca")
    c = c.loc[:, (c != 0).any()]
    curto = {"G40": "Epilepsia", "I20": "Angina", "I50": "Insuficiência cardíaca", "I64": "AVC (não especificado)",
             "J15": "Pneumonia bacteriana", "J21": "Bronquiolite", "J44": "DPOC", "J45": "Asma",
             "K92": "Hemorragia digestiva", "N39": "Infecção urinária"}
    c.index = [curto.get(d[:3], d[4:30]) for d in c.index]
    c = c.loc[c.sum(axis=1).sort_values(ascending=False).index]
    fig, ax = plt.subplots(figsize=(15.5, 6.8))
    ax.imshow(c.values, cmap=SEQ, aspect="auto")
    ax.set_xticks(range(c.shape[1]), [f.replace("80+", "80 ou +") for f in c.columns])
    ax.set_yticks(range(c.shape[0]), c.index)
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    lim = c.values.max() * 0.45
    for i in range(c.shape[0]):
        for j in range(c.shape[1]):
            v = c.values[i, j]
            ax.text(j, i, br(v), ha="center", va="center", fontsize=15, color=BG if v > lim else INK)
    ax.xaxis.tick_top()
    return svg(fig, "g-idade")


def g_equipes(con):
    c = consulta(con, "c6_drill_across_equipes_icsap.sql")
    x = range(len(c))
    rot = [f"{MESES[m - 1]}\n{a}" if m == 1 else MESES[m - 1] for a, m in zip(c.ano, c.mes)]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(17, 7.2), sharex=True, gridspec_kw={"hspace": 0.35})
    a1.plot(x, c.cobertura_esf_eap_pct, color=MUTE, linestyle=(0, (5, 4)))
    a1.plot(x, c.cobertura_esf_pct, color=INK)
    a1.set_ylim(0, 70)
    a1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    y_esf = c.cobertura_esf_pct.iloc[0]
    teto_min, teto_max = c.cobertura_esf_eap_pct.min(), c.cobertura_esf_eap_pct.max()
    a1.text(0.4, y_esf - 8, f"{br(y_esf, 1)}% Saúde da Família", color=INK, fontsize=16, va="top")
    a1.text(0.4, 63, f"teto com eAP, {br(teto_min, 1)}–{br(teto_max, 1)}%", color=MUTE, fontsize=16, va="center")
    a1.set_title("cobertura estimada da APS", loc="left", fontsize=18, color=INK)
    a2.plot(x, c.icsap_por_10mil, color=INK, marker="o", markersize=7)
    a2.set_ylim(0, c.icsap_por_10mil.max() * 1.3)
    a2.set_title("internações sensíveis à APS por 10 mil habitantes, por mês", loc="left", fontsize=18, color=INK)
    a2.set_xticks(list(x), rot)
    return svg(fig, "g-equipes")


def g_bairros(con):
    c = consulta(con, "c7_bairros_icsap.sql").head(10)
    fig, ax = plt.subplots(figsize=(12, 6.4))
    barras_h(ax, list(c.bairro), c.internacoes_icsap, destaque=0)
    ax.set_xlabel("internações sensíveis à APS de residentes, 2023 e 2024", fontsize=15)
    return svg(fig, "g-bairros")


def g_gravidade(con):
    c = consulta(con, "c8_gravidade_custo_icsap.sql").set_index("icsap")
    fig, ax = plt.subplots(figsize=(11, 5.8))
    rotulos = ["óbito", "UTI"]
    sim = [c.loc["Sim", "pct_obito"], c.loc["Sim", "pct_uti"]]
    nao = [c.loc["Não", "pct_obito"], c.loc["Não", "pct_uti"]]
    y = [0, 1]
    ax.barh([v + 0.18 for v in y], sim, height=0.34, color=INK, label="sensíveis à APS")
    ax.barh([v - 0.18 for v in y], nao, height=0.34, color="none", edgecolor=INK, hatch="///",
            linewidth=2, label="demais internações")
    for yi, v in zip(y, sim):
        ax.text(v, yi + 0.18, "  " + br(v, 1) + "%", va="center", fontsize=16, color=INK)
    for yi, v in zip(y, nao):
        ax.text(v, yi - 0.18, "  " + br(v, 1) + "%", va="center", fontsize=16, color=INK)
    ax.set_yticks(y, rotulos)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="y", visible=False)
    ax.set_xlim(0, max(sim + nao) * 1.35)
    ax.legend(loc="lower right", fontsize=16)
    ax.set_xlabel("% das internações de residentes, 2023 e 2024", fontsize=16)
    return svg(fig, "g-gravidade")


def todos(db):
    con = duckdb.connect(str(db), read_only=True)
    return {n: f(con) for n, f in [("TEMPO", g_tempo), ("CAUSAS", g_causas), ("IDOSOS", g_idosos),
                                    ("IDADE", g_idade), ("EQUIPES", g_equipes), ("BAIRROS", g_bairros),
                                    ("GRAVIDADE", g_gravidade)]}
