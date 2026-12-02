"""Monta notebook/dw_aps_sao_carlos_tp2.ipynb (fonte da verdade das células) e, com --executar, roda e salva as saídas.

Uso: python notebook/ferramentas/montar_notebook_tp2.py [--executar]
O banco usado é notebook/dados/dw_aps_sao_carlos_tp2.duckdb (ou o caminho em DW_TP2_DB).
"""
import sys
from pathlib import Path

import nbformat as nbf

NB = Path(__file__).resolve().parents[1] / "dw_aps_sao_carlos_tp2.ipynb"
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
C = []

C.append(md("""# Data Warehouse da Atenção Primária em São Carlos – Trabalho Prático 2
**SCC0245 – Processamento Analítico de Dados · ICMC-USP**

Este notebook executa as consultas analíticas do DW e mostra, para cada uma, **a consulta SQL, o resultado em tabela
e o resultado em gráfico**. O DW é criado e povoado só por scripts SQL (`sql/01` a `05`), chamados por
`etl/03_carregar_dw.py`; a extração fica em `etl/01` e `etl/02`. Repositório: https://github.com/germanojorge/dw-aps-sao-carlos

**População e período, salvo indicação:** residentes de São Carlos (SP), internações de 2023-01-01 a 2024-12-31 pela
**data de internação**. **ICSAP** = internação por condição sensível à atenção primária (Portaria SAS/MS nº 221/2008),
pelo **diagnóstico principal** da AIH (CID-10). **Idoso** = 60 anos ou mais (Estatuto da Pessoa Idosa).

Os gráficos são salvos em `relatorio/tp2/figuras/`."""))

C.append(code('''import os, subprocess, sys
from pathlib import Path
import duckdb
import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import Markdown, display

RAIZ = Path.cwd().parent                       # o notebook roda de dentro de notebook/
DB = Path(os.environ.get("DW_TP2_DB", "dados/dw_aps_sao_carlos_tp2.duckdb"))
FIG = RAIZ / "relatorio" / "tp2" / "figuras"
FIG.mkdir(parents=True, exist_ok=True)

RECARREGAR = False   # True: recria o DW a partir do staging (etl/03_carregar_dw.py, ~10 s)
if RECARREGAR or not DB.exists():
    subprocess.run([sys.executable, str(RAIZ / "etl" / "03_carregar_dw.py")], check=True)

con = duckdb.connect(str(DB), read_only=True)
pd.set_option("display.max_rows", 40)
pd.set_option("display.max_colwidth", 60)
print("DW:", DB.name)'''))

C.append(code('''# Validação da carga (sql/05_validacao.sql grava o resultado na tabela validacao)
con.sql("SELECT grupo, verificacao, esperado, obtido, ok FROM validacao WHERE ok IS NOT NULL OR grupo = 'Informativo'").df()'''))

C.append(code('''# Estilo dos gráficos: paleta validada (azul/laranja passam nos testes de daltonismo e contraste),
# marcas finas, grade discreta, um só eixo y por gráfico.
AZUL, LARANJA, CINZA = "#2a78d6", "#eb6834", "#8a8984"
TEXTO, TEXTO2, GRADE = "#0b0b0b", "#52514e", "#e6e6e3"
SEQ = mpl.colors.LinearSegmentedColormap.from_list("azul", ["#f4f8fd", "#9ec5f4", "#3987e5", "#1c5cab", "#0d366b"])
mpl.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 220, "font.family": "DejaVu Sans", "font.size": 10,
    "axes.edgecolor": GRADE, "axes.labelcolor": TEXTO2, "axes.titlecolor": TEXTO, "axes.titlesize": 12,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRADE, "grid.linewidth": 0.8, "xtick.color": TEXTO2, "ytick.color": TEXTO2,
    "legend.frameon": False, "lines.linewidth": 2, "axes.axisbelow": True})

def br(v, casas=0):
    """Número no formato brasileiro (1.234,5)."""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")

def consulta(arquivo):
    """Mostra o SQL do arquivo, executa no DW e devolve o resultado (exibido como tabela na célula)."""
    sql = (RAIZ / "sql" / "consultas" / arquivo).read_text(encoding="utf-8")
    display(Markdown(f"`sql/consultas/{arquivo}`\\n```sql\\n{sql.strip()}\\n```"))
    return con.sql(sql).df()

import textwrap
from matplotlib.ticker import FuncFormatter, MaxNLocator
MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]

def quebra(t, n=38):
    return "\\n".join(textwrap.wrap(str(t), n))

def rotulos_mes(anos, meses):
    """Mês abreviado em todos os pontos; o ano só aparece em janeiro (e no primeiro ponto)."""
    return [f"{MESES[m - 1]}\\n{a}" if (m == 1 or i == 0) else MESES[m - 1] for i, (a, m) in enumerate(zip(anos, meses))]

def titulo(fig, texto, sub=None):
    fig.suptitle(texto, x=0.01, ha="left", fontweight="bold", fontsize=13)
    if sub:
        fig.text(0.01, 0.935, sub, ha="left", va="top", fontsize=9.5, color=TEXTO2)

def salvar(fig, nome, fonte="Fonte: SIH-SUS/DATASUS; elaboração própria.", topo=0.9):
    fig.tight_layout(rect=(0, 0, 1, topo))
    fig.text(0.01, 0, fonte, fontsize=8, color=TEXTO2, ha="left", va="top")   # abaixo de tudo
    fig.savefig(FIG / f"{nome}.png", bbox_inches="tight", facecolor="white")
    plt.show()

def barras(ax, rotulos, valores, cor=AZUL, fmt=br):
    """Barras horizontais em ordem decrescente (a maior no topo), com o valor na ponta."""
    y = range(len(valores))[::-1]
    ax.barh(list(y), valores, color=cor, height=0.7)
    ax.set_yticks(list(y), rotulos)
    ax.grid(axis="y", visible=False)
    for yi, v in zip(y, valores):
        ax.text(v, yi, " " + fmt(v), va="center", fontsize=8.5, color=TEXTO)
    ax.xaxis.set_major_locator(MaxNLocator(5))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: fmt(v)))
    ax.margins(x=0.14)'''))

# ---------- Consulta 1 ----------
C.append(md("""## Consulta 1 – Internações evitáveis ao longo do tempo (roll-up)
**Pergunta:** quantas ICSAP tiveram os residentes de São Carlos em cada mês de 2023 e 2024 e como esse total evolui por
trimestre e por ano?
**Tipo:** roll-up na hierarquia de tempo da `dim_data` (mês → trimestre → ano), com `GROUP BY ROLLUP`: cada nível
agrega o anterior. **Medida:** nº de internações (soma de `qtd_internacoes`)."""))
C.append(code('''c1 = consulta("c1_rollup_icsap_tempo.sql")
c1'''))
C.append(code('''mes = c1[c1.nivel == "mês"].reset_index(drop=True)
tri = c1[c1.nivel == "trimestre"].set_index(["ano", "trimestre"])["internacoes_icsap"]
anos = c1[c1.nivel == "ano"].set_index("ano")["internacoes_icsap"]
x = range(len(mes))
media_tri = [tri[(a, t)] / 3 for a, t in zip(mes.ano, mes.trimestre)]

fig, ax = plt.subplots(figsize=(10, 4.6))
ax.plot(x, mes.internacoes_icsap, color=AZUL, marker="o", markersize=4, label="Internações no mês")
ax.step(x, media_tri, where="mid", color=LARANJA, linewidth=1.5, linestyle="--", label="Média mensal do trimestre")
ax.set_xticks(list(x), rotulos_mes(mes.ano, mes.mes), fontsize=8.5)
ax.set_ylim(0, mes.internacoes_icsap.max() * 1.2)
ax.set_ylabel("internações")
ax.legend(loc="lower right", ncols=2)
titulo(fig, "Internações que a atenção básica poderia ter evitado – residentes de São Carlos",
       f"Por data de internação. Total: {br(anos[2023])} em 2023 e {br(anos[2024])} em 2024.")
salvar(fig, "c1_icsap_mensal", topo=0.88)'''))
C.append(md("""**Leitura.** O volume mensal fica estável nos oito trimestres: não há alta nem queda contínua.
A taxa anual com a população do Censo (254.857) fica perto de 1.030 a 1.050 por 100 mil. A RIPSA (MRB.4.02, AIH tipo 1,
população estimada; dados abertos do SUS, arquivo de abril de 2026) registra 2.633 e 2.681 internações no município,
4 e 5 acima desta contagem, e taxas de 1.000,7 e 1.010,6 por 100 mil. Isso fica próximo do Brasil (1.006,4 e 1.026,0)
e acima do estado de São Paulo (833,7 e 851,6). Os números exatos do relatório saem do DW e do agregado
`notebook/dados/referencia/ripsa_mgdi_ms_qu3_agregado.csv`."""))

# ---------- Consulta 2 ----------
C.append(md("""## Consulta 2 – Do que são as internações evitáveis (drill-down)
**Pergunta:** entre as ICSAP de residentes (2023–2024), quais grupos de condições mais pesam e, dentro do principal grupo,
quais doenças (categorias da CID-10) explicam o volume?
**Tipo:** drill-down na hierarquia de `dim_diagnostico` (grupo ICSAP → categoria CID-10): o segundo nível detalha o
grupo com mais internações, escolhido por subconsulta. O nível seguinte (subcategoria) não acrescenta nada aqui: a
categoria principal, **I64 (AVC não especificado como hemorrágico ou isquêmico)**, não tem subcategorias na CID-10."""))
C.append(code('''c2a = consulta("c2a_drilldown_diagnostico_grupo.sql")
c2a'''))
C.append(code('''fig, ax = plt.subplots(figsize=(9, 6))
barras(ax, [g[3:] for g in c2a.grupo_icsap], c2a.internacoes)
ax.set_xlabel("internações em 2023–2024")
titulo(fig, "Do que são as internações evitáveis", "Grupos de causas (Portaria 221/2008), residentes de São Carlos, 2023–2024")
salvar(fig, "c2a_icsap_grupos", topo=0.9)'''))
C.append(code('''c2b = consulta("c2b_drilldown_diagnostico_categoria.sql")
c2b'''))
C.append(code('''fig, ax = plt.subplots(figsize=(9, 4.8))
barras(ax, [quebra(f"{c} {n}", 46) for c, n in zip(c2b.categoria_cod, c2b.categoria)], c2b.internacoes)
ax.set_xlabel("internações em 2023–2024")
titulo(fig, f"Dentro de “{c2b.grupo_icsap[0][3:]}”: quais doenças",
       f"{br(c2b.pct_do_grupo[0], 0)}% são “AVC não especificado”: o tipo de AVC não foi registrado")
salvar(fig, "c2b_icsap_categorias", topo=0.88)'''))
C.append(md("""**Leitura.** O maior grupo é o das doenças cerebrovasculares, e a maior parte dele é o código I64,
AVC sem tipo. O grupo “doenças pulmonares” da portaria mistura bronquiolite (J21, quase toda em crianças) com doença
pulmonar crônica: não descrevê-lo como só crônico. Hipertensão, como diagnóstico principal, não está entre os grupos
de maior volume."""))

# ---------- Consulta 3 ----------
C.append(md("""## Consulta 3 – O SIA não vê a produção do posto (drill-down)
**Limite, antes do gráfico:** desde o e-SUS, a produção da atenção primária vai para o SISAB. No SIA, as UBS e USF
de São Carlos têm produção zero. Esta consulta existe para descer a hierarquia de procedimento e para documentar
esse limite. Ela não descreve o trabalho do posto.
**Pergunta:** que tipos de procedimento ambulatorial os estabelecimentos de São Carlos mais realizaram em 2023–2024
(quantidade e valor aprovados), do grupo até o procedimento?
**Tipo:** drill-down na hierarquia de `dim_procedimento` (grupo → subgrupo → forma de organização → procedimento),
sempre detalhando o item de maior quantidade do nível anterior. **Medidas:** `qtd_aprovada` e `valor_aprovado`
(aditivas), pelo mês de processamento do SIA."""))
for n, arq in [("c3a", "c3a_drilldown_procedimento_grupo.sql"), ("c3b", "c3b_drilldown_procedimento_subgrupo.sql"),
               ("c3c", "c3c_drilldown_procedimento_forma.sql"), ("c3d", "c3d_drilldown_procedimento.sql")]:
    C.append(code(f'''{n} = consulta("{arq}")
{n}'''))
C.append(code('''niveis = [(c3a, "grupo", "Grupos de procedimentos"), (c3b, "subgrupo", f"Subgrupos de “{c3b.grupo[0]}”"),
          (c3c, "forma_organizacao", f"Formas de organização de “{c3c.subgrupo[0]}”"),
          (c3d, "procedimento", f"Procedimentos de “{c3d.forma_organizacao[0]}”")]
mil = lambda v: br(v / 1000, 0) + " mil"
for i, (df, col, nome_nivel) in enumerate(niveis, 1):
    df = df.head(8)
    fig, ax = plt.subplots(figsize=(9, 0.45 * len(df) + 1.4))
    barras(ax, [quebra(str(r).capitalize(), 48) for r in df[col]], df.qtd_aprovada, fmt=mil)
    ax.set_xlabel("procedimentos aprovados em 2023–2024 (estabelecimentos de São Carlos)")
    ax.set_title(f"{i}. {nome_nivel}")
    salvar(fig, f"c3_nivel{i}", "Fonte: SIA-SUS/DATASUS; elaboração própria.")'''))
C.append(md("""**Leitura.** O ramo de maior quantidade é exame diagnóstico, não consulta de atenção primária.
O drill-down segue sempre o item de maior volume, então não desce para a barra pequena de promoção e prevenção."""))

# ---------- Consulta 4 ----------
C.append(md("""## Consulta 4 – Idosos em 2024: causas, sexo e tempo de internação (slice and dice)
**Pergunta:** em 2024, entre residentes de São Carlos com 60 anos ou mais, quais diagnósticos principais (categoria da
CID-10) mais causaram ICSAP, separando homens e mulheres, e qual a média de dias de permanência?
**Tipo:** slice (ano = 2024) e dice (ciclo de vida = Idoso, ICSAP = Sim, sexo ∈ {M, F}, residência = São Carlos),
que recortam um subcubo de `fato_internacao`. **Medidas:** nº de internações (aditiva) e média de permanência
(soma dos dias ÷ nº de internações; não aditiva)."""))
C.append(code('''c4 = consulta("c4_slice_dice_idosos_2024.sql")
c4'''))
C.append(code('''curto4 = {"I64": "AVC (tipo não especificado)", "I50": "Insuficiência cardíaca", "I20": "Angina",
          "N39": "Infecção urinária", "J44": "DPOC", "K92": "Hemorragia digestiva",
          "J15": "Pneumonia bacteriana", "A46": "Erisipela", "J40": "Bronquite", "A09": "Gastroenterite"}
t = c4.pivot(index=["categoria_cod", "categoria"], columns="sexo", values="internacoes").fillna(0)
t = t.loc[c4.drop_duplicates("categoria_cod").set_index(["categoria_cod", "categoria"]).index][::-1]
y = range(len(t))
fig, ax = plt.subplots(figsize=(9.5, 6))
for k, (sexo, cor) in enumerate([("Feminino", LARANJA), ("Masculino", AZUL)]):   # homens em cima, como na legenda
    pos = [v + (k - 0.5) * 0.38 for v in y]
    ax.barh(pos, t[sexo], height=0.36, color=cor, label="Mulheres" if sexo == "Feminino" else "Homens")
    for p_, v in zip(pos, t[sexo]):
        ax.text(v, p_, " " + br(v), va="center", fontsize=8, color=TEXTO)
ax.set_yticks(list(y), [curto4.get(c, quebra(n, 32)) for c, n in t.index], fontsize=9)
ax.grid(axis="y", visible=False)
h, l = ax.get_legend_handles_labels()
ax.legend(h[::-1], l[::-1], loc="lower right")
ax.set_xlabel("internações em 2024")
titulo(fig, "Idosos (60 anos ou mais): principais causas de internação evitável",
       "Residentes de São Carlos internados em 2024, por sexo")
salvar(fig, "c4_idosos_2024_sexo", topo=0.9)

m = c4.pivot(index="categoria_cod", columns="sexo", values="media_dias_permanencia")
print("Média de dias de permanência (mulheres | homens):")
print(m.loc[t.index.get_level_values(0)[::-1]].to_string())'''))
C.append(md("""**Leitura.** Nos dois sexos, AVC sem tipo e insuficiência cardíaca lideram a contagem de idosos em 2024.
A diferença de média de permanência na insuficiência cardíaca vem de poucas internações longas: a mediana é o resumo
mais estável. Este recorte repete, em 2024 e por sexo, o que o mapa de idade mostra para os dois anos."""))

# ---------- Consulta 5 ----------
C.append(md("""## Consulta 5 – Doenças × idade (pivot)
**Pergunta:** como as ICSAP de residentes (2023–2024) se distribuem entre as 10 doenças mais frequentes (categorias da
CID-10) e as faixas etárias? E a mesma tabela com os eixos trocados?
**Tipo:** pivot (rotação): o mesmo agregado (doença × faixa etária) é apresentado com doenças nas linhas e faixas nas
colunas e, depois, com os eixos trocados. A rotação é feita no SQL, com o `PIVOT` do DuckDB."""))
C.append(code('''c5a = consulta("c5a_pivot_doenca_faixa.sql")
c5a'''))
C.append(code('''c5b = consulta("c5b_pivot_faixa_doenca.sql")
c5b'''))
C.append(code('''def calor(df, titulo, nome, rot_x=0):
    df = df.loc[:, (df != 0).any()]               # remove colunas só com zero (ex.: idade ignorada)
    fig, ax = plt.subplots(figsize=(1.05 * df.shape[1] + 3, 0.5 * df.shape[0] + 2))
    im = ax.imshow(df.values, cmap=SEQ, aspect="auto")
    ax.set_xticks(range(df.shape[1]), df.columns, rotation=rot_x, ha="right" if rot_x else "center")
    ax.set_yticks(range(df.shape[0]), df.index)
    ax.grid(False)
    lim = df.values.max() * 0.55
    for (i, j), v in pd.DataFrame(df.values).stack().items():
        ax.text(j, i, br(v), ha="center", va="center", fontsize=8, color="white" if v > lim else TEXTO)
    ax.set_title(titulo, pad=10)
    salvar(fig, nome, topo=1)

curto5 = {"G40": "Epilepsia", "I20": "Angina", "I50": "Insuficiência cardíaca", "I64": "AVC (não especificado)",
          "J15": "Pneumonia bacteriana", "J21": "Bronquiolite", "J44": "DPOC", "J45": "Asma",
          "K92": "Hemorragia digestiva", "N39": "Infecção urinária"}
a = c5a.set_index("doenca")
a.index = [curto5.get(d[:3], d[4:40]) for d in a.index]
a = a.loc[a.sum(axis=1).sort_values(ascending=False).index]
calor(a, "Internações evitáveis por doença e faixa etária – São Carlos, 2023–2024", "c5a_heatmap_doenca_faixa")
b = c5b.set_index("faixa_etaria")
b.columns = [curto5.get(str(c)[:3], quebra(str(c), 14)) for c in b.columns]
calor(b, "Mesma tabela, eixos trocados: faixa etária × doença", "c5b_heatmap_faixa_doenca")'''))
C.append(md("""**Leitura.** A célula é contagem, não taxa por habitante: uma faixa etária maior fica mais escura
mesmo com o mesmo risco. Dois desenhos aparecem: bronquiolite (e asma) nas crianças de 0 a 4 anos, e AVC,
insuficiência cardíaca e angina a partir dos 40."""))

# ---------- Consulta 6 ----------
C.append(md("""## Consulta 6 – Oferta de equipes × internações evitáveis (drill-across)
**Pergunta:** mês a mês em 2023–2024, quantas equipes de Saúde da Família (eSF) e de Atenção Primária (eAP) estavam
ativas em São Carlos, qual a cobertura estimada (equipes × 3.500 pessoas ÷ população do Censo 2022) e qual a taxa de
ICSAP de residentes por 10 mil habitantes?
**Tipo:** drill-across entre `fato_equipe_ativa_mensal` (estrela das equipes) e `fato_internacao` (estrela das
internações): cada fato é agregado separadamente por (ano, mês), atributos conformes de `dim_mes` e `dim_data`, e só
depois os resultados são juntados. A produção ambulatorial não entra: a produção da APS vai para o SISAB, não para o SIA.
**Atenção:** 3.500 pessoas por equipe de Saúde da Família é o parâmetro da Nota Técnica nº 2/2025-SAPS/MS.
O teto com eAP conta cada equipe tipo 76 como uma eSF. A nota reduz a eAP de 20 h para 1.750 pessoas e a de 30 h
para 2.625, e este CNES não traz a carga horária."""))
C.append(code('''c6 = consulta("c6_drill_across_equipes_icsap.sql")
c6'''))
C.append(code('''x = range(len(c6))
rot = rotulos_mes(c6.ano, c6.mes)
fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True)
a1.plot(x, c6.cobertura_esf_eap_pct, color=LARANJA, label="eSF + eAP (teto)")
a1.plot(x, c6.cobertura_esf_pct, color=AZUL, label="Só Saúde da Família (eSF)")
a1.set_ylim(0, 70); a1.set_ylabel("% da população")
a1.legend(loc="upper right", ncols=2)
a1.set_title("Cobertura estimada da atenção primária")
a1.annotate(f"{c6.equipes_esf.iloc[-1]} eSF o período todo", (len(c6) - 1, c6.cobertura_esf_pct.iloc[-1]),
            xytext=(-5, -14), textcoords="offset points", ha="right", fontsize=8.5, color=TEXTO2)
a2.plot(x, c6.icsap_por_10mil, color=AZUL, marker="o", markersize=4)
a2.set_ylim(0, c6.icsap_por_10mil.max() * 1.25); a2.set_ylabel("por 10 mil hab.")
a2.set_title("Internações evitáveis de residentes por 10 mil habitantes, no mês")
a2.set_xticks(list(x), rot, fontsize=8.5)
titulo(fig, "São Carlos, 2023–2024: oferta de equipes e internações evitáveis",
       "Cobertura = equipes × 3.500 pessoas ÷ 254.857 habitantes. Parâmetro da Nota Técnica 2/2025-SAPS/MS.")
salvar(fig, "c6_equipes_icsap", "Fontes: CNES e SIH-SUS/DATASUS; IBGE, Censo 2022; Nota Técnica 2/2025-SAPS/MS.", topo=0.9)'''))
C.append(md("""**Leitura.** Houve 23 equipes de Saúde da Família em todos os meses. Com 3.500 pessoas por equipe
(Nota Técnica nº 2/2025-SAPS/MS) e o Censo de 2022, a cobertura estimada fica em 31,6%. O teto que soma as equipes
de atenção primária conta cada tipo 76 como uma equipe de Saúde da Família; a nota oficial reduz essa equipe pela
carga horária, que este CNES não distingue. A oscilação mensal das internações ocorreu com a equipe parada: não dá
para ligar uma coisa à outra."""))

# ---------- Consulta 7 ----------
C.append(md("""## Consulta 7 – Bairros de residência (consulta extra)
**Pergunta:** em quais bairros de São Carlos moram as pessoas com mais ICSAP (2023–2024) e que parte das internações
de cada bairro era evitável?
**Tipo:** slice na hierarquia de `dim_localidade` (município = São Carlos) com agregação no nível bairro.
**Limites:** é contagem, não taxa (o IBGE não publica população por bairro para São Carlos), e bairros pequenos ficam em
“Outros bairros”, para não expor pacientes. A % de ICSAP no bairro não depende do tamanho do bairro e é comparada com a
da cidade."""))
C.append(code('''c7 = consulta("c7_bairros_icsap.sql")
c7'''))
C.append(code('''t = c7.head(12)
fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 5.2), sharey=True, gridspec_kw={"width_ratios": [1.2, 1]})
barras(a1, list(t.bairro), t.internacoes_icsap)
a1.set_xlabel("internações evitáveis, 2023–2024")
a1.set_title("Quantas internações evitáveis")
y = range(len(t))[::-1]
ref = t.pct_icsap_cidade.iloc[0]
a2.axvline(ref, color=CINZA, linewidth=1.2, linestyle="--")
a2.text(ref, len(t) - 0.4, f" média da cidade: {br(ref, 1)}%", fontsize=8.5, color=TEXTO2, va="bottom")
a2.hlines(list(y), ref, t.pct_icsap, color=GRADE, linewidth=2)
a2.scatter(t.pct_icsap, list(y), color=AZUL, s=40, zorder=3)
for yi, v in zip(y, t.pct_icsap):
    a2.text(v, yi + 0.25, br(v, 1) + "%", ha="center", fontsize=8, color=TEXTO)
a2.grid(axis="y", visible=False)
a2.set_xlabel("% das internações do bairro que eram evitáveis")
a2.set_title("Que parte era evitável")
titulo(fig, "Bairros de residência com mais internações evitáveis – São Carlos, 2023–2024",
       "Contagem, não taxa: não há população oficial por bairro. A % ao lado não depende do tamanho do bairro.")
salvar(fig, "c7_bairros", "Fontes: SIH-SUS/DATASUS; ViaCEP (CEP → bairro); elaboração própria.", topo=0.88)'''))
C.append(md("""**Leitura.** É contagem, não taxa. O bairro nomeado não cobre todas as internações, e outra parte
foi agrupada em “Outros bairros” para não expor pacientes. A ViaCEP parou antes do fim da lista de CEPs. Este
ranking não serve para escolher território."""))

C.append(md("""## Consulta 8 – Gravidade e custo (slice)
**Pergunta:** entre as internações de residentes em 2023–2024, as sensíveis à atenção primária custaram quanto,
com que frequência foram à UTI ou terminaram em óbito, e qual a mediana de permanência, em comparação com as demais?
**Tipo:** slice em ICSAP = Sim ou Não, no recorte de residentes e do período. **Medidas:** `valor_total` (aditiva),
contagem de óbito e de UTI (a partir de `dim_junk_internacao`) e mediana de `dias_permanencia` (não aditiva).
**Limite:** descreve gravidade e custo. Não identifica a equipe."""))
C.append(code('''c8 = consulta("c8_gravidade_custo_icsap.sql")
c8'''))
C.append(code('''t = c8.set_index("icsap")
fig, ax = plt.subplots(figsize=(9, 4.8))
rot = ["óbito", "UTI"]
sim = [t.loc["Sim", "pct_obito"], t.loc["Sim", "pct_uti"]]
nao = [t.loc["Não", "pct_obito"], t.loc["Não", "pct_uti"]]
y = [0, 1]
ax.barh([v + 0.18 for v in y], sim, height=0.34, color=AZUL, label="Sensíveis à APS")
ax.barh([v - 0.18 for v in y], nao, height=0.34, color=LARANJA, label="Demais internações")
ax.set_yticks(y, rot)
ax.set_xlabel("% das internações de residentes, 2023–2024")
ax.legend(loc="lower right")
titulo(fig, "Internações sensíveis são mais graves do que as demais",
       f"Custo total das sensíveis: R$ {br(t.loc['Sim', 'valor_total_reais'] / 1e6, 1)} milhões. "
       f"Mediana de permanência: {br(t.loc['Sim', 'mediana_dias'], 0)} dias, contra {br(t.loc['Não', 'mediana_dias'], 0)}.")
salvar(fig, "c8_gravidade_custo", topo=0.86)'''))
C.append(md("""**Leitura.** Entre os residentes, a internação sensível vai mais à UTI, dura mais e termina em óbito
com mais frequência do que as demais. O custo total é a unidade em que a secretaria compara essa conta com uma equipe.
O custo médio por internação é próximo do das demais. Nada disso aponta qual equipe falhou."""))

nb = nbf.v4.new_notebook(cells=C, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3",
                                                            "language": "python"}, "language_info": {"name": "python"}})
nbf.write(nb, NB)
print("gerado:", NB)
if "--executar" in sys.argv:
    from nbclient import NotebookClient
    NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(NB.parent)}}).execute()
    nbf.write(nb, NB)
    print("executado e salvo")
