-- Área de staging: views sobre os arquivos extraídos (caminhos relativos a notebook/dados) e tabelas de códigos.
-- Nenhuma regra de negócio aqui além de tipar e padronizar os códigos (trim, zeros à esquerda).

-- ---------- dados do DATASUS ----------
CREATE OR REPLACE VIEW stg_sih AS          -- SIH-RD sem CEP/nascimento (02_extrair_referencias.py)
SELECT ID_INTERNACAO AS id_internacao, IDENT AS ident, ANO_CMPT || lpad(MES_CMPT, 2, '0') AS competencia,
       left(MUNIC_RES, 6) AS mun_res, left(MUNIC_MOV, 6) AS mun_mov, lpad(CNES, 7, '0') AS cnes,
       lpad(PROC_REA, 10, '0') AS cod_proc, upper(replace(trim(DIAG_PRINC), '.', '')) AS cid,
       SEXO AS sexo_cod, try_cast(IDADE AS INTEGER) AS idade_valor, COD_IDADE AS idade_unidade,
       try_cast(DIAS_PERM AS INTEGER) AS dias_perm, try_cast(VAL_TOT AS DECIMAL(12, 2)) AS val_tot,
       MORTE AS morte, lpad(CAR_INT, 2, '0') AS car_int, try_cast(UTI_MES_TO AS INTEGER) AS uti_dias,
       try_strptime(DT_INTER, '%Y%m%d')::DATE AS dt_inter, try_strptime(DT_SAIDA, '%Y%m%d')::DATE AS dt_saida,
       nullif(trim(BAIRRO_RES), '') AS bairro_res
FROM read_parquet('staging_tp2/sih_rd_*.parquet');

CREATE OR REPLACE VIEW stg_sia AS          -- SIA-PA do TP1 (não foi baixado de novo)
SELECT PA_MVM AS competencia, lpad(PA_CODUNI, 7, '0') AS cnes, left(PA_MUNPCN, 6) AS mun_res,
       left(PA_UFMUN, 6) AS mun_atend, lpad(PA_PROC_ID, 10, '0') AS cod_proc, trim(PA_CBOCOD) AS cbo,
       upper(trim(PA_SEXO)) AS sexo_cod, try_cast(PA_IDADE AS INTEGER) AS idade,
       coalesce(try_cast(PA_QTDPRO AS BIGINT), 0) AS qtd_apresentada,
       coalesce(try_cast(PA_QTDAPR AS BIGINT), 0) AS qtd_aprovada,
       coalesce(try_cast(PA_VALPRO AS DECIMAL(14, 2)), 0) AS valor_apresentado,
       coalesce(try_cast(PA_VALAPR AS DECIMAL(14, 2)), 0) AS valor_aprovado
FROM read_parquet('staging/sia_pa_*.parquet');

CREATE OR REPLACE VIEW stg_cnes_ep AS
SELECT COMPETEN AS competencia, lpad(CNES, 7, '0') AS cnes, left(CODUFMUN, 6) AS cod_municipio,
       trim(IDEQUIPE) AS id_equipe, lpad(TIPO_EQP, 2, '0') AS tipo_eqp, trim(NOME_EQP) AS nome_equipe,
       try_cast(DT_ATIVA AS INTEGER) AS dt_ativa, try_cast(DT_DESAT AS INTEGER) AS dt_desat
FROM read_parquet('staging_tp2/cnes_ep_*.parquet');

CREATE OR REPLACE VIEW stg_cnes_st AS      -- só o registro mais recente de cada estabelecimento (dez/2023 ou dez/2024)
SELECT lpad(CNES, 7, '0') AS cnes, left(CODUFMUN, 6) AS cod_municipio, lpad(TP_UNID, 2, '0') AS tp_unid,
       TPGESTAO AS tpgestao, VINC_SUS AS vinc_sus, NAT_JUR AS nat_jur, lpad(TURNO_AT, 2, '0') AS turno_at
FROM read_parquet('staging_tp2/cnes_st_*.parquet')
QUALIFY row_number() OVER (PARTITION BY lpad(CNES, 7, '0') ORDER BY COMPETEN DESC) = 1;

-- ---------- referências externas ----------
CREATE OR REPLACE VIEW ref_ibge AS SELECT * FROM read_csv('referencia/ibge_municipios_br.csv', all_varchar = true);
CREATE OR REPLACE VIEW ref_api_cnes AS
SELECT * FROM read_csv('referencia/api_cnes_estabelecimentos_tp2.csv', all_varchar = true);
CREATE OR REPLACE VIEW ref_cid_capitulo AS SELECT * FROM read_csv('referencia/cid10_capitulos.csv', all_varchar = true);
CREATE OR REPLACE VIEW ref_cid_grupo AS SELECT * FROM read_csv('referencia/cid10_grupos.csv', all_varchar = true);
CREATE OR REPLACE VIEW ref_cid_categoria AS SELECT * FROM read_csv('referencia/cid10_categorias.csv', all_varchar = true);
CREATE OR REPLACE VIEW ref_cid_subcategoria AS
SELECT * FROM read_csv('referencia/cid10_subcategorias.csv', all_varchar = true);
CREATE OR REPLACE MACRO ref_cbo(nivel) AS TABLE
    SELECT code AS codigo, name AS nome FROM read_csv('referencia/cbo_' || nivel || '.csv', all_varchar = true);
CREATE OR REPLACE MACRO ref_sigtap(nivel) AS TABLE
    SELECT codigo, nome FROM read_csv('referencia/sigtap_' || nivel || '.csv', all_varchar = true);
-- tabelas do TabWin (TAB_CNES); o nome da natureza jurídica vem como "24  124-4 Municipio"
CREATE OR REPLACE MACRO ref_tab_cnes(nome) AS TABLE
    SELECT codigo, regexp_replace(nome, '^\d+\s+\d{3}-\d\s+|^\d+\s+\d{4}\s+|^\d{5}\s+', '') AS nome
    FROM read_csv('referencia/cnes_' || nome || '.csv', all_varchar = true);

-- ---------- tabelas de códigos definidas pelo grupo ----------
-- Nível de atenção a partir do tipo de unidade (classificação do grupo, a mesma do TP1)
CREATE OR REPLACE TABLE cod_nivel_atencao (tipo_unidade_cod VARCHAR, nivel_atencao VARCHAR);
INSERT INTO cod_nivel_atencao VALUES
    ('01', 'Atenção Primária'), ('02', 'Atenção Primária'), ('71', 'Atenção Primária'), ('74', 'Atenção Primária'),
    ('20', 'Urgência e Emergência'), ('21', 'Urgência e Emergência'), ('42', 'Urgência e Emergência'),
    ('73', 'Urgência e Emergência'), ('05', 'Hospitalar'), ('07', 'Hospitalar'), ('15', 'Hospitalar'),
    ('62', 'Hospitalar'), ('04', 'Atenção Especializada'), ('22', 'Atenção Especializada'),
    ('36', 'Atenção Especializada'), ('39', 'Atenção Especializada'), ('70', 'Atenção Especializada'),
    ('77', 'Atenção Especializada');

-- Tipos de equipe (conferidos no TP1 com EQUIPE.dbf do TAB_CNES) e a categoria definida pelo grupo
CREATE OR REPLACE TABLE cod_tipo_equipe (tipo_equipe_cod VARCHAR, tipo_equipe VARCHAR, categoria_equipe VARCHAR);
INSERT INTO cod_tipo_equipe VALUES
    ('70', 'eSF – Equipe de Saúde da Família', 'Saúde da Família'),
    ('76', 'eAP – Equipe de Atenção Primária', 'Atenção Primária'),
    ('71', 'eSB – Equipe de Saúde Bucal', 'Saúde Bucal'),
    ('72', 'eMulti / NASF', 'Multiprofissional'),
    ('73', 'eCR – Consultório na Rua', 'Outras'),
    ('04', 'EACS – Equipe de Agentes Comunitários de Saúde', 'Atenção Primária'),
    ('22', 'EMAD tipo I – Atenção Domiciliar', 'Outras'),
    ('23', 'EMAP – Apoio à Atenção Domiciliar', 'Outras'),
    ('01', 'ESF (codificação antiga)', 'Saúde da Família'),
    ('02', 'ESF com saúde bucal M1 (antiga)', 'Saúde da Família'),
    ('03', 'ESF com saúde bucal M2 (antiga)', 'Saúde da Família');

-- ICSAP: Portaria SAS/MS nº 221/2008. Cada faixa compara o prefixo do CID com o tamanho do código inicial
-- (ex.: 'J153'-'J154' só pega J153 e J154; 'A15'-'A16' pega todas as subcategorias de A15 e A16).
CREATE OR REPLACE TABLE cod_icsap (grupo_icsap VARCHAR, inicio VARCHAR, fim VARCHAR);
INSERT INTO cod_icsap
SELECT grupo, split_part(f, '-', 1), coalesce(nullif(split_part(f, '-', 2), ''), split_part(f, '-', 1))
FROM (SELECT grupo, unnest(string_split(faixas, ' ')) AS f FROM (VALUES
    ('01 Preveníveis por imunização e condições sensíveis',
     'A33-A37 A95 B16 B05-B06 B26 G000 A170 A19 A15-A16 A18 A171-A179 I00-I02 A51-A53 B50-B54 B77'),
    ('02 Gastroenterites infecciosas', 'E86 A00-A09'),
    ('03 Anemia', 'D50'),
    ('04 Deficiências nutricionais', 'E40-E46 E50-E64'),
    ('05 Infecções de ouvido, nariz e garganta', 'H66 J00-J03 J06 J31'),
    ('06 Pneumonias bacterianas', 'J13-J14 J153-J154 J158-J159 J181'),
    ('07 Asma', 'J45-J46'),
    ('08 Doenças pulmonares', 'J20-J21 J40-J44 J47'),
    ('09 Hipertensão', 'I10-I11'),
    ('10 Angina', 'I20'),
    ('11 Insuficiência cardíaca', 'I50 J81'),
    ('12 Doenças cerebrovasculares', 'I63-I67 I69 G45-G46'),
    ('13 Diabetes mellitus', 'E10-E14'),
    ('14 Epilepsias', 'G40-G41'),
    ('15 Infecção no rim e trato urinário', 'N10-N12 N30 N34 N390'),
    ('16 Infecção da pele e tecido subcutâneo', 'A46 L01-L04 L08'),
    ('17 Doença inflamatória de órgãos pélvicos femininos', 'N70-N73 N75-N76'),
    ('18 Úlcera gastrointestinal', 'K25-K28 K920-K922'),
    ('19 Doenças relacionadas ao pré-natal e parto', 'O23 A50 P350')) AS t (grupo, faixas));

CREATE OR REPLACE TABLE cod_carater (car_int VARCHAR, carater VARCHAR);
INSERT INTO cod_carater VALUES ('01', 'Eletivo'), ('02', 'Urgência'), ('03', 'Acidente de trabalho'),
    ('04', 'Acidente de trajeto'), ('05', 'Outros acidentes de trânsito'), ('06', 'Outras lesões');

-- Categoria profissional por família CBO (definida pelo grupo, a mesma do TP1)
CREATE OR REPLACE TABLE cod_categoria_cbo (familia_cod VARCHAR, categoria_profissional VARCHAR);
INSERT INTO cod_categoria_cbo VALUES ('2251', 'Médico'), ('2252', 'Médico'), ('2253', 'Médico'), ('2231', 'Médico'),
    ('2235', 'Enfermeiro'), ('3222', 'Técnico/auxiliar de enfermagem'), ('2232', 'Cirurgião-dentista'),
    ('5151', 'Agente comunitário de saúde');

CREATE OR REPLACE TABLE cod_faixa_etaria (inicio INTEGER, fim INTEGER, faixa_etaria VARCHAR, ciclo_vida VARCHAR);
INSERT INTO cod_faixa_etaria VALUES (0, 4, '00-04', 'Criança'), (5, 9, '05-09', 'Criança'),
    (10, 14, '10-14', 'Adolescente'), (15, 19, '15-19', 'Adolescente'), (20, 39, '20-39', 'Adulto'),
    (40, 59, '40-59', 'Adulto'), (60, 69, '60-69', 'Idoso'), (70, 79, '70-79', 'Idoso'), (80, 120, '80+', 'Idoso');

CREATE OR REPLACE TABLE cod_mes (mes INTEGER, nome_mes VARCHAR);
INSERT INTO cod_mes VALUES (1, 'Jan'), (2, 'Fev'), (3, 'Mar'), (4, 'Abr'), (5, 'Mai'), (6, 'Jun'),
    (7, 'Jul'), (8, 'Ago'), (9, 'Set'), (10, 'Out'), (11, 'Nov'), (12, 'Dez');

-- ---------- regras de integração reutilizadas na carga ----------
-- Idade em anos completos. SIH: COD_IDADE 4 = anos, 5 = centenas (100 + valor), 0–3 = dias/meses (< 1 ano).
CREATE OR REPLACE MACRO idade_sih(valor, unidade) AS
    CASE WHEN unidade = '4' THEN valor WHEN unidade = '5' THEN 100 + valor
         WHEN unidade IN ('0', '1', '2', '3') THEN 0 END;
CREATE OR REPLACE MACRO idade_valida(anos) AS CASE WHEN anos BETWEEN 0 AND 120 THEN anos END;
-- Sexo. SIH: 1 = masculino, 2 ou 3 = feminino. SIA: M/F. No DW: M, F, I (ignorado).
CREATE OR REPLACE MACRO sexo_dw(cod) AS
    CASE WHEN cod IN ('1', 'M') THEN 'M' WHEN cod IN ('2', '3', 'F') THEN 'F' ELSE 'I' END;
-- Diagnóstico ICSAP: primeiro grupo cuja faixa contém o CID
CREATE OR REPLACE MACRO grupo_icsap(c) AS
    (SELECT min(grupo_icsap) FROM cod_icsap WHERE left(c, length(inicio)) BETWEEN inicio AND fim);
