-- DW da atenção primária em São Carlos (SCC0245, Trabalho Prático 2) – criação das tabelas (DuckDB)
-- Convenções:
--   * toda dimensão tem chave artificial inteira (sk_*); sk = 0 é o membro "Não informado";
--   * os fatos apontam sempre para um membro existente (FK NOT NULL; 0 quando o código não é encontrado);
--   * "a ≤ b" nos comentários: a é o nível mais detalhado da hierarquia.
-- Regras entre tabelas (ex.: saída não anterior à internação, grupo CID coerente com o capítulo) ficam em
-- 05_validacao.sql, porque um CHECK só enxerga a própria linha.
-- O script pode ser executado de novo: apaga e recria tudo (fatos antes das dimensões, por causa das FKs).

DROP TABLE IF EXISTS fato_equipe_ativa_mensal;
DROP TABLE IF EXISTS fato_internacao;
DROP TABLE IF EXISTS fato_producao_ambulatorial;
DROP TABLE IF EXISTS dim_data;
DROP TABLE IF EXISTS dim_mes;
DROP TABLE IF EXISTS dim_equipe;
DROP TABLE IF EXISTS dim_estabelecimento;
DROP TABLE IF EXISTS dim_localidade;
DROP TABLE IF EXISTS dim_procedimento;
DROP TABLE IF EXISTS dim_diagnostico;
DROP TABLE IF EXISTS dim_perfil_paciente;
DROP TABLE IF EXISTS dim_cbo;
DROP TABLE IF EXISTS dim_junk_internacao;

-- ============================== DIMENSÕES DE TEMPO ==============================

-- Dia. Usada em dois papéis por fato_internacao: data da internação e data da saída.
-- Hierarquias: data ≤ mês ≤ trimestre ≤ semestre ≤ ano  e  data ≤ dia da semana
-- (mês, trimestre e semestre só são níveis quando combinados com o ano).
CREATE TABLE dim_data (
    sk_data        INTEGER PRIMARY KEY,
    data           DATE UNIQUE,                         -- nula só no membro 0
    dia            TINYINT  NOT NULL CHECK (dia BETWEEN 0 AND 31),
    dia_semana_num TINYINT  NOT NULL CHECK (dia_semana_num BETWEEN 0 AND 7),   -- 1 = segunda ... 7 = domingo
    dia_semana     VARCHAR  NOT NULL,
    mes            TINYINT  NOT NULL CHECK (mes BETWEEN 0 AND 12),
    nome_mes       VARCHAR  NOT NULL,
    trimestre      TINYINT  NOT NULL CHECK (trimestre BETWEEN 0 AND 4),
    semestre       TINYINT  NOT NULL CHECK (semestre BETWEEN 0 AND 2),
    ano            SMALLINT NOT NULL,
    CHECK ((sk_data = 0) = (data IS NULL)),
    CHECK (data IS NULL OR (ano = year(data) AND mes = month(data) AND dia = day(data)
                            AND dia_semana_num = isodow(data))),
    CHECK (sk_data = 0 OR (trimestre = (mes + 2) // 3 AND semestre = (mes + 5) // 6))
);

-- Mês. Dimensão reduzida (shrunken rollup) de dim_data, para os fatos mensais por natureza (CNES e SIA).
-- É conforme com dim_data: mesmos atributos e valores; o drill-across usa (ano, mes).
CREATE TABLE dim_mes (
    sk_mes    INTEGER PRIMARY KEY,
    mes       TINYINT  NOT NULL CHECK (mes BETWEEN 0 AND 12),
    nome_mes  VARCHAR  NOT NULL,
    trimestre TINYINT  NOT NULL CHECK (trimestre BETWEEN 0 AND 4),
    semestre  TINYINT  NOT NULL CHECK (semestre BETWEEN 0 AND 2),
    ano       SMALLINT NOT NULL,
    UNIQUE (ano, mes),
    CHECK (sk_mes = 0 OR (mes >= 1 AND trimestre = (mes + 2) // 3 AND semestre = (mes + 5) // 6))
);

-- ============================== DEMAIS DIMENSÕES ==============================

-- Equipe de saúde (CNES-EP). Absorve a antiga dim_tipo_equipe. SCD tipo 1: guarda o nome mais recente.
-- Hierarquia: equipe ≤ tipo_equipe ≤ categoria_equipe
CREATE TABLE dim_equipe (
    sk_equipe         INTEGER PRIMARY KEY,
    id_equipe         VARCHAR NOT NULL UNIQUE,          -- IDEQUIPE
    nome_equipe       VARCHAR NOT NULL,
    ano_ativacao      SMALLINT,                         -- de DT_ATIVA (AAAAMM)
    mes_ativacao      TINYINT CHECK (mes_ativacao BETWEEN 1 AND 12),
    tipo_equipe_cod   VARCHAR NOT NULL,
    tipo_equipe       VARCHAR NOT NULL,
    categoria_equipe  VARCHAR NOT NULL
);

-- Estabelecimento de saúde (CNES-ST + API do CNES + IBGE + TAB_CNES).
-- Hierarquias: cnes ≤ tipo_unidade ≤ nivel_atencao;  cnes ≤ bairro ≤ município ≤ região imediata ≤ UF;
--              município ≤ região de saúde
CREATE TABLE dim_estabelecimento (
    sk_estabelecimento        INTEGER PRIMARY KEY,
    cnes                      VARCHAR NOT NULL UNIQUE,
    nome                      VARCHAR NOT NULL,
    tipo_unidade_cod          VARCHAR NOT NULL,
    tipo_unidade              VARCHAR NOT NULL,
    nivel_atencao             VARCHAR NOT NULL,
    gestao                    VARCHAR NOT NULL,
    vinculo_sus               VARCHAR NOT NULL CHECK (vinculo_sus IN ('Sim', 'Não', 'Não informado')),
    natureza_juridica_cod     VARCHAR NOT NULL,
    natureza_juridica         VARCHAR NOT NULL,
    turno_atendimento         VARCHAR NOT NULL,
    atendimento_ambulatorial  VARCHAR NOT NULL CHECK (atendimento_ambulatorial IN ('Sim', 'Não', 'Não informado')),
    atendimento_hospitalar    VARCHAR NOT NULL CHECK (atendimento_hospitalar IN ('Sim', 'Não', 'Não informado')),
    centro_cirurgico          VARCHAR NOT NULL CHECK (centro_cirurgico IN ('Sim', 'Não', 'Não informado')),
    cep                       VARCHAR NOT NULL,         -- CEP do estabelecimento (não é do paciente)
    bairro                    VARCHAR NOT NULL,
    latitude                  DOUBLE,
    longitude                 DOUBLE,
    cod_municipio             VARCHAR NOT NULL,
    municipio                 VARCHAR NOT NULL,
    regiao_saude              VARCHAR NOT NULL,
    regiao_imediata           VARCHAR NOT NULL,
    uf                        VARCHAR NOT NULL
);

-- Local de residência do paciente. Grão: bairro. Cada município tem uma linha "Bairro não informado".
-- Hierarquias: bairro ≤ município ≤ região imediata ≤ região intermediária ≤ UF
--              município ≤ microrregião ≤ mesorregião;  município ≤ região de saúde
-- Bairros com poucas internações ficam em "Outros bairros", para reduzir o risco de identificar pacientes.
CREATE TABLE dim_localidade (
    sk_localidade            INTEGER PRIMARY KEY,
    bairro                   VARCHAR NOT NULL,
    cod_municipio            VARCHAR NOT NULL,          -- 6 dígitos (padrão DATASUS)
    municipio                VARCHAR NOT NULL,
    populacao_municipio_2022 INTEGER,                   -- Censo 2022; repete em cada bairro: nunca somar
    microrregiao             VARCHAR NOT NULL,
    mesorregiao              VARCHAR NOT NULL,
    regiao_saude             VARCHAR NOT NULL,
    regiao_imediata          VARCHAR NOT NULL,
    regiao_intermediaria     VARCHAR NOT NULL,
    uf                       VARCHAR NOT NULL,
    UNIQUE (cod_municipio, bairro)
);

-- Procedimento da tabela SUS (SIGTAP), compartilhado por SIA e SIH.
-- Hierarquia: procedimento ≤ forma de organização ≤ subgrupo ≤ grupo
CREATE TABLE dim_procedimento (
    sk_procedimento       INTEGER PRIMARY KEY,
    cod_procedimento      VARCHAR NOT NULL UNIQUE,
    procedimento          VARCHAR NOT NULL,
    forma_organizacao_cod VARCHAR NOT NULL,
    forma_organizacao     VARCHAR NOT NULL,
    subgrupo_cod          VARCHAR NOT NULL,
    subgrupo              VARCHAR NOT NULL,
    grupo_cod             VARCHAR NOT NULL,
    grupo                 VARCHAR NOT NULL
);

-- Diagnóstico principal da internação (CID-10) e classificação ICSAP (Portaria SAS/MS nº 221/2008).
-- Hierarquias: cid ≤ categoria ≤ grupo_cid ≤ capítulo  e  cid ≤ grupo_icsap ≤ icsap
-- Categorias sem subcategoria (ex.: I10) vêm com 3 caracteres: nesse caso subcategoria = categoria.
CREATE TABLE dim_diagnostico (
    sk_diagnostico INTEGER PRIMARY KEY,
    cid            VARCHAR NOT NULL UNIQUE,             -- 3 ou 4 caracteres, sem ponto
    subcategoria   VARCHAR NOT NULL,
    categoria_cod  VARCHAR NOT NULL,
    categoria      VARCHAR NOT NULL,
    grupo_cid_cod  VARCHAR NOT NULL,                    -- ex.: I60-I69
    grupo_cid      VARCHAR NOT NULL,
    capitulo_num   TINYINT NOT NULL CHECK (capitulo_num BETWEEN 0 AND 22),
    capitulo       VARCHAR NOT NULL,
    icsap          VARCHAR NOT NULL CHECK (icsap IN ('Sim', 'Não', 'Não informado')),
    grupo_icsap    VARCHAR NOT NULL,
    CHECK (sk_diagnostico = 0 OR categoria_cod = left(cid, 3)),
    CHECK ((icsap = 'Não') = (grupo_icsap = 'Não ICSAP'))
);

-- Perfil do paciente: sexo × idade em anos (0 a 120; nula = ignorada), com todas as combinações.
-- Hierarquia: idade ≤ faixa_etaria ≤ ciclo_vida (Idoso = 60 anos ou mais, Estatuto da Pessoa Idosa)
CREATE TABLE dim_perfil_paciente (
    sk_perfil    INTEGER PRIMARY KEY,
    sexo         VARCHAR NOT NULL CHECK (sexo IN ('M', 'F', 'I')),
    sexo_desc    VARCHAR NOT NULL,
    idade        SMALLINT CHECK (idade BETWEEN 0 AND 120),
    idade_desc   VARCHAR NOT NULL,                      -- "37 anos", "Ignorada"
    faixa_etaria VARCHAR NOT NULL,
    ciclo_vida   VARCHAR NOT NULL CHECK (ciclo_vida IN ('Criança', 'Adolescente', 'Adulto', 'Idoso', 'Ignorado')),
    UNIQUE (sexo, idade_desc),
    CHECK ((idade IS NULL) = (ciclo_vida = 'Ignorado')),
    CHECK (idade IS NULL OR (idade >= 60) = (ciclo_vida = 'Idoso')),
    CHECK (sk_perfil = 0 OR idade_desc = coalesce(idade || ' anos', 'Ignorada'))
);

-- Ocupação do profissional (CBO 2002).
-- Hierarquia: ocupação ≤ família ≤ subgrupo ≤ subgrupo principal ≤ grande grupo;  família ≤ categoria_profissional
CREATE TABLE dim_cbo (
    sk_cbo                 INTEGER PRIMARY KEY,
    cbo                    VARCHAR NOT NULL UNIQUE,
    ocupacao               VARCHAR NOT NULL,
    familia_cod            VARCHAR NOT NULL,
    familia                VARCHAR NOT NULL,
    subgrupo_cod           VARCHAR NOT NULL,
    subgrupo               VARCHAR NOT NULL,
    subgrupo_principal_cod VARCHAR NOT NULL,
    subgrupo_principal     VARCHAR NOT NULL,
    grande_grupo_cod       VARCHAR NOT NULL,
    grande_grupo           VARCHAR NOT NULL,
    categoria_profissional VARCHAR NOT NULL             -- derivada da família
);

-- Tabela bugiganga: indicadores de baixa cardinalidade da internação. Sem hierarquia.
CREATE TABLE dim_junk_internacao (
    sk_junk             INTEGER PRIMARY KEY,
    carater_atendimento VARCHAR NOT NULL,
    obito               VARCHAR NOT NULL CHECK (obito IN ('Sim', 'Não', 'Não informado')),
    uti                 VARCHAR NOT NULL CHECK (uti IN ('Sim', 'Não', 'Não informado')),
    UNIQUE (carater_atendimento, obito, uti)
);

-- ============================== FATOS ==============================

-- Grão: uma equipe ativa em um estabelecimento em um mês (snapshot periódico, fato sem fato).
-- Nº de equipes = COUNT(*): soma entre equipes e estabelecimentos, mas NÃO ao longo dos meses (semiaditiva).
CREATE TABLE fato_equipe_ativa_mensal (
    sk_mes             INTEGER NOT NULL REFERENCES dim_mes (sk_mes),
    sk_equipe          INTEGER NOT NULL REFERENCES dim_equipe (sk_equipe),
    sk_estabelecimento INTEGER NOT NULL REFERENCES dim_estabelecimento (sk_estabelecimento),
    PRIMARY KEY (sk_mes, sk_equipe, sk_estabelecimento)
);

-- Grão: uma internação (AIH, sem as de continuação). Período pela data de internação: 2023-01-01 a 2024-12-31.
-- id_internacao (dimensão degenerada) é um número sequencial sorteado: substitui o nº da AIH por privacidade.
CREATE TABLE fato_internacao (
    id_internacao            INTEGER PRIMARY KEY,
    sk_data_internacao       INTEGER NOT NULL REFERENCES dim_data (sk_data),
    sk_data_saida            INTEGER NOT NULL REFERENCES dim_data (sk_data),
    sk_estabelecimento       INTEGER NOT NULL REFERENCES dim_estabelecimento (sk_estabelecimento),
    sk_procedimento          INTEGER NOT NULL REFERENCES dim_procedimento (sk_procedimento),
    sk_diagnostico           INTEGER NOT NULL REFERENCES dim_diagnostico (sk_diagnostico),
    sk_perfil                INTEGER NOT NULL REFERENCES dim_perfil_paciente (sk_perfil),
    sk_localidade_residencia INTEGER NOT NULL REFERENCES dim_localidade (sk_localidade),
    sk_junk                  INTEGER NOT NULL REFERENCES dim_junk_internacao (sk_junk),
    qtd_internacoes          TINYINT NOT NULL CHECK (qtd_internacoes = 1),          -- aditiva
    dias_permanencia         INTEGER NOT NULL CHECK (dias_permanencia >= 0),        -- aditiva
    valor_total              DECIMAL(12, 2) NOT NULL CHECK (valor_total >= 0)       -- aditiva (R$)
);

-- Grão: estabelecimento × procedimento × mês de processamento × perfil × local de residência × CBO.
-- Todas as medidas são aditivas; a taxa de aprovação (aprovada / apresentada) é derivada, não armazenada.
-- O SIA só traz o município de residência: a localidade é sempre a linha "Bairro não informado" do município.
CREATE TABLE fato_producao_ambulatorial (
    sk_mes                   INTEGER NOT NULL REFERENCES dim_mes (sk_mes),
    sk_estabelecimento       INTEGER NOT NULL REFERENCES dim_estabelecimento (sk_estabelecimento),
    sk_procedimento          INTEGER NOT NULL REFERENCES dim_procedimento (sk_procedimento),
    sk_perfil                INTEGER NOT NULL REFERENCES dim_perfil_paciente (sk_perfil),
    sk_localidade_residencia INTEGER NOT NULL REFERENCES dim_localidade (sk_localidade),
    sk_cbo                   INTEGER NOT NULL REFERENCES dim_cbo (sk_cbo),
    qtd_apresentada          BIGINT NOT NULL CHECK (qtd_apresentada >= 0),
    qtd_aprovada             BIGINT NOT NULL CHECK (qtd_aprovada >= 0),
    valor_apresentado        DECIMAL(14, 2) NOT NULL CHECK (valor_apresentado >= 0),
    valor_aprovado           DECIMAL(14, 2) NOT NULL CHECK (valor_aprovado >= 0),
    PRIMARY KEY (sk_mes, sk_estabelecimento, sk_procedimento, sk_perfil, sk_localidade_residencia, sk_cbo)
);

-- ============================== COMENTÁRIOS NO CATÁLOGO ==============================
COMMENT ON TABLE fato_equipe_ativa_mensal   IS 'Uma linha = uma equipe ativa em um estabelecimento em um mês (fato sem fato, snapshot periódico)';
COMMENT ON TABLE fato_internacao            IS 'Uma linha = uma internação (AIH), pela data real de internação, 2023-2024';
COMMENT ON TABLE fato_producao_ambulatorial IS 'Estabelecimento × procedimento × mês × perfil × residência × CBO';
COMMENT ON TABLE dim_data                   IS 'Dia; dois papéis em fato_internacao (internação e saída)';
COMMENT ON TABLE dim_mes                    IS 'Mês; dimensão reduzida de dim_data, conforme por (ano, mes)';
COMMENT ON COLUMN dim_localidade.populacao_municipio_2022 IS 'Repetida em cada bairro do município: nunca somar';
