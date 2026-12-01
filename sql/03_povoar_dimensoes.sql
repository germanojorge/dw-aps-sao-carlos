-- Povoamento das dimensões a partir do staging (02_staging.sql).
-- Padrão: membro 0 = "Não informado"; demais chaves numeradas pela chave natural (row_number).

-- Internações no escopo do DW: sem AIH de continuação (IDENT = 5), internadas entre 2023-01-01 e 2024-12-31,
-- de residentes de São Carlos ou internados em São Carlos.
CREATE OR REPLACE VIEW stg_internacao AS
SELECT * FROM stg_sih
WHERE ident <> '5' AND dt_inter BETWEEN DATE '2023-01-01' AND DATE '2024-12-31'
  AND (mun_res = '354890' OR mun_mov = '354890');

-- ---------- dim_data: dias de 2023 a 2025 (a saída pode cair em 2025) ----------
INSERT INTO dim_data VALUES (0, NULL, 0, 0, 'Não informado', 0, 'Não informado', 0, 0, 0);
INSERT INTO dim_data
SELECT row_number() OVER (ORDER BY d), d, day(d), isodow(d),
       ['Segunda', 'Terça', 'Quarta', 'Quinta', 'Sexta', 'Sábado', 'Domingo'][isodow(d)],
       month(d), m.nome_mes, quarter(d), CASE WHEN month(d) <= 6 THEN 1 ELSE 2 END, year(d)
FROM (SELECT unnest(generate_series(DATE '2023-01-01', DATE '2025-12-31', INTERVAL 1 DAY))::DATE AS d) s
JOIN cod_mes m ON m.mes = month(d);

-- ---------- dim_mes: derivada de dim_data (mesmos valores, por isso conforme) ----------
INSERT INTO dim_mes VALUES (0, 0, 'Não informado', 0, 0, 0);
INSERT INTO dim_mes
SELECT row_number() OVER (ORDER BY ano, mes), mes, nome_mes, trimestre, semestre, ano
FROM (SELECT DISTINCT ano, mes, nome_mes, trimestre, semestre FROM dim_data WHERE sk_data > 0);

-- ---------- dim_equipe (SCD tipo 1: atributos do registro mais recente de cada equipe) ----------
INSERT INTO dim_equipe VALUES (0, 'N/I', 'Não informado', NULL, NULL, 'N/I', 'Não informado', 'Não informado');
INSERT INTO dim_equipe
SELECT row_number() OVER (ORDER BY e.id_equipe), e.id_equipe, coalesce(e.nome_equipe, 'Sem nome'),
       CASE WHEN e.dt_ativa % 100 BETWEEN 1 AND 12 AND e.dt_ativa // 100 BETWEEN 1990 AND 2030 THEN e.dt_ativa // 100 END,
       CASE WHEN e.dt_ativa % 100 BETWEEN 1 AND 12 AND e.dt_ativa // 100 BETWEEN 1990 AND 2030 THEN e.dt_ativa % 100 END,
       e.tipo_eqp, coalesce(t.tipo_equipe, 'Tipo ' || e.tipo_eqp), coalesce(t.categoria_equipe, 'Outras')
FROM (SELECT * FROM stg_cnes_ep QUALIFY row_number() OVER (PARTITION BY id_equipe ORDER BY competencia DESC) = 1) e
LEFT JOIN cod_tipo_equipe t ON t.tipo_equipe_cod = e.tipo_eqp;

-- ---------- dim_localidade: "Bairro não informado" de todo município + bairros de residência em São Carlos ----------
CREATE OR REPLACE TEMP TABLE tmp_municipio AS
SELECT i.cod_municipio, i.municipio, try_cast(i.populacao_2022 AS INTEGER) AS populacao,
       coalesce(i.microrregiao, 'Não informado') AS microrregiao, coalesce(i.mesorregiao, 'Não informado') AS mesorregiao,
       coalesce(rs.nome, CASE WHEN i.uf = 'SP' THEN 'Não informado' ELSE 'Fora de SP' END) AS regiao_saude,
       coalesce(i.regiao_imediata, 'Não informado') AS regiao_imediata,
       coalesce(i.regiao_intermediaria, 'Não informado') AS regiao_intermediaria, i.uf
FROM ref_ibge i LEFT JOIN ref_tab_cnes('regiao_saude_sp') rs ON rs.codigo = i.cod_municipio;

INSERT INTO dim_localidade VALUES (0, 'Não informado', 'N/I', 'Não informado', NULL, 'Não informado', 'Não informado',
                                   'Não informado', 'Não informado', 'Não informado', 'N/I');
INSERT INTO dim_localidade
SELECT row_number() OVER (ORDER BY b.cod_municipio, b.bairro <> 'Bairro não informado', b.bairro), b.bairro, m.*
FROM (SELECT cod_municipio, 'Bairro não informado' AS bairro FROM tmp_municipio
      UNION
      SELECT DISTINCT '354890', bairro_res FROM stg_internacao WHERE mun_res = '354890' AND bairro_res IS NOT NULL) b
JOIN tmp_municipio m USING (cod_municipio);

-- ---------- dim_estabelecimento: CNES-ST (prioridade) + API do CNES + IBGE + TAB_CNES ----------
INSERT INTO dim_estabelecimento VALUES (0, 'N/I', 'Não informado', 'N/I', 'Não informado', 'Não informado',
    'Não informado', 'Não informado', 'N/I', 'Não informado', 'Não informado', 'Não informado', 'Não informado',
    'Não informado', 'N/I', 'Não informado', NULL, NULL, 'N/I', 'Não informado', 'Não informado', 'Não informado', 'N/I');
CREATE OR REPLACE MACRO sim_nao(v) AS
    CASE try_cast(v AS DOUBLE) WHEN 1 THEN 'Sim' WHEN 0 THEN 'Não' ELSE 'Não informado' END;
INSERT INTO dim_estabelecimento
WITH codigos AS (
    SELECT cnes FROM stg_internacao UNION SELECT cnes FROM stg_sia UNION SELECT cnes FROM stg_cnes_ep),
base AS (
    SELECT c.cnes, s.*, a.*,
           coalesce(s.tp_unid, lpad(regexp_extract(a.codigo_tipo_unidade, '^\d+'), 2, '0')) AS tp,
           coalesce(s.cod_municipio, regexp_extract(a.codigo_municipio, '^\d{6}')) AS mun,
           coalesce(s.nat_jur, regexp_extract(a.descricao_natureza_juridica_estabelecimento, '^\d{4}')) AS nj
    FROM codigos c LEFT JOIN stg_cnes_st s USING (cnes) LEFT JOIN ref_api_cnes a USING (cnes))
SELECT row_number() OVER (ORDER BY b.cnes), b.cnes,
       coalesce(nullif(trim(b.nome_fantasia), ''), 'CNES ' || b.cnes),
       coalesce(b.tp, 'N/I'), coalesce(tu.nome, 'Tipo ' || b.tp, 'Não informado'),
       coalesce(na.nivel_atencao, 'Outros'),
       CASE b.tpgestao WHEN 'M' THEN 'Municipal' WHEN 'E' THEN 'Estadual' WHEN 'D' THEN 'Dupla' ELSE 'Não informado' END,
       CASE b.vinc_sus WHEN '1' THEN 'Sim' WHEN '0' THEN 'Não' ELSE 'Não informado' END,
       coalesce(b.nj, 'N/I'), coalesce(nj.nome, 'Não informado'),
       coalesce(tr.nome, upper(b.descricao_turno_atendimento), 'Não informado'),
       sim_nao(b.estabelecimento_possui_atendimento_ambulatorial), sim_nao(b.estabelecimento_possui_atendimento_hospitalar),
       sim_nao(b.estabelecimento_possui_centro_cirurgico),
       coalesce(b.codigo_cep_estabelecimento, 'N/I'), coalesce(nullif(trim(b.bairro_estabelecimento), ''), 'Não informado'),
       try_cast(b.latitude_estabelecimento_decimo_grau AS DOUBLE), try_cast(b.longitude_estabelecimento_decimo_grau AS DOUBLE),
       coalesce(b.mun, 'N/I'), coalesce(m.municipio, 'Não informado'), coalesce(m.regiao_saude, 'Não informado'),
       coalesce(m.regiao_imediata, 'Não informado'), coalesce(m.uf, 'N/I')
FROM base b
LEFT JOIN ref_tab_cnes('tipo_unidade') tu ON tu.codigo = b.tp
LEFT JOIN cod_nivel_atencao na ON na.tipo_unidade_cod = b.tp
LEFT JOIN ref_tab_cnes('natureza_juridica') nj ON nj.codigo = b.nj
LEFT JOIN ref_tab_cnes('turno') tr ON tr.codigo = b.turno_at
LEFT JOIN tmp_municipio m ON m.cod_municipio = b.mun;

-- ---------- dim_procedimento (SIGTAP 12/2024) ----------
INSERT INTO dim_procedimento VALUES (0, 'N/I', 'Não informado', 'N/I', 'Não informado', 'N/I', 'Não informado',
                                     'N/I', 'Não informado');
INSERT INTO dim_procedimento
SELECT row_number() OVER (ORDER BY c.cod), c.cod, coalesce(p.nome, 'Procedimento fora da SIGTAP 12/2024'),
       left(c.cod, 6), coalesce(f.nome, 'Não informado'), left(c.cod, 4), coalesce(s.nome, 'Não informado'),
       left(c.cod, 2), coalesce(g.nome, 'Não informado')
FROM (SELECT cod_proc AS cod FROM stg_internacao UNION SELECT cod_proc FROM stg_sia) c
LEFT JOIN ref_sigtap('procedimento') p ON p.codigo = c.cod
LEFT JOIN ref_sigtap('forma_organizacao') f ON f.codigo = left(c.cod, 6)
LEFT JOIN ref_sigtap('subgrupo') s ON s.codigo = left(c.cod, 4)
LEFT JOIN ref_sigtap('grupo') g ON g.codigo = left(c.cod, 2)
WHERE c.cod SIMILAR TO '[0-9]{10}' AND c.cod <> '0000000000';

-- ---------- dim_diagnostico (CID-10 do DATASUS + ICSAP) ----------
INSERT INTO dim_diagnostico VALUES (0, 'N/I', 'Não informado', 'N/I', 'Não informado', 'N/I', 'Não informado', 0,
                                    'Não informado', 'Não informado', 'Não informado');
INSERT INTO dim_diagnostico
WITH c AS (SELECT DISTINCT cid, left(cid, 3) AS cat, grupo_icsap(cid) AS gi FROM stg_internacao
           WHERE regexp_full_match(cid, '[A-Z][0-9]{2}[0-9X]?'))
SELECT dense_rank() OVER (ORDER BY c.cid), c.cid,
       coalesce(sc.DESCRICAO, ct.DESCRICAO, 'Código fora da CID-10 (versão 2008)'),
       c.cat, coalesce(ct.DESCRICAO, 'Código fora da CID-10 (versão 2008)'),
       coalesce(g.CATINIC || '-' || g.CATFIM, 'N/I'), coalesce(g.DESCRICAO, 'Não informado'),
       coalesce(cp.NUMCAP::TINYINT, 0), coalesce(cp.DESCRICAO, 'Não informado'),
       CASE WHEN c.gi IS NULL THEN 'Não' ELSE 'Sim' END, coalesce(c.gi, 'Não ICSAP')
FROM c
LEFT JOIN ref_cid_subcategoria sc ON sc.SUBCAT = c.cid
LEFT JOIN ref_cid_categoria ct ON ct.CAT = c.cat
LEFT JOIN ref_cid_grupo g ON c.cat BETWEEN g.CATINIC AND g.CATFIM
LEFT JOIN ref_cid_capitulo cp ON c.cat BETWEEN cp.CATINIC AND cp.CATFIM
-- o arquivo de grupos tem grupos dentro de grupos (ex.: C00-C75 contém C00-C14): fica o mais específico
QUALIFY row_number() OVER (PARTITION BY c.cid ORDER BY g.CATINIC DESC NULLS LAST, g.CATFIM) = 1;

-- ---------- dim_perfil_paciente: todas as combinações sexo × idade (0–120 e ignorada) ----------
INSERT INTO dim_perfil_paciente VALUES (0, 'I', 'Não informado', NULL, 'Não informado', 'Não informado', 'Ignorado');
INSERT INTO dim_perfil_paciente
SELECT row_number() OVER (ORDER BY s.ordem, i.idade NULLS LAST), s.sexo, s.sexo_desc, i.idade,
       coalesce(i.idade || ' anos', 'Ignorada'), coalesce(f.faixa_etaria, 'Ignorada'), coalesce(f.ciclo_vida, 'Ignorado')
FROM (VALUES (1, 'M', 'Masculino'), (2, 'F', 'Feminino'), (3, 'I', 'Ignorado')) s (ordem, sexo, sexo_desc)
CROSS JOIN (SELECT unnest(generate_series(0, 120)) AS idade UNION ALL SELECT NULL) i
LEFT JOIN cod_faixa_etaria f ON i.idade BETWEEN f.inicio AND f.fim;

-- ---------- dim_cbo (CBO 2002) ----------
INSERT INTO dim_cbo VALUES (0, 'N/I', 'Não informado', 'N/I', 'Não informado', 'N/I', 'Não informado', 'N/I',
                            'Não informado', 'N/I', 'Não informado', 'Não informado');
INSERT INTO dim_cbo
SELECT row_number() OVER (ORDER BY c.cbo), c.cbo, coalesce(o.nome, 'Ocupação fora da CBO 2002'),
       left(c.cbo, 4), coalesce(f.nome, 'Não informado'), left(c.cbo, 3), coalesce(sg.nome, 'Não informado'),
       left(c.cbo, 2), coalesce(sp.nome, 'Não informado'), left(c.cbo, 1), coalesce(gg.nome, 'Não informado'),
       coalesce(k.categoria_profissional, 'Outros profissionais')
FROM (SELECT DISTINCT cbo FROM stg_sia WHERE cbo <> '') c
LEFT JOIN ref_cbo('ocupacao') o ON o.codigo = c.cbo
LEFT JOIN ref_cbo('familia') f ON f.codigo = left(c.cbo, 4)
LEFT JOIN ref_cbo('subgrupo') sg ON sg.codigo = left(c.cbo, 3)
LEFT JOIN ref_cbo('subgrupo_principal') sp ON sp.codigo = left(c.cbo, 2)
LEFT JOIN ref_cbo('grande_grupo') gg ON gg.codigo = left(c.cbo, 1)
LEFT JOIN cod_categoria_cbo k ON k.familia_cod = left(c.cbo, 4);

-- ---------- dim_junk_internacao: só as combinações que ocorrem ----------
CREATE OR REPLACE MACRO junk_carater(c) AS coalesce((SELECT carater FROM cod_carater WHERE car_int = c), 'Não informado');
CREATE OR REPLACE MACRO junk_obito(m) AS CASE m WHEN '1' THEN 'Sim' WHEN '0' THEN 'Não' ELSE 'Não informado' END;
CREATE OR REPLACE MACRO junk_uti(d) AS CASE WHEN d > 0 THEN 'Sim' WHEN d = 0 THEN 'Não' ELSE 'Não informado' END;
INSERT INTO dim_junk_internacao VALUES (0, 'Não informado', 'Não informado', 'Não informado');
INSERT INTO dim_junk_internacao
SELECT row_number() OVER (ORDER BY c, o, u), c, o, u
FROM (SELECT DISTINCT junk_carater(car_int) AS c, junk_obito(morte) AS o, junk_uti(uti_dias) AS u FROM stg_internacao);
