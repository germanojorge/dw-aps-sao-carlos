-- Validação da carga. Cada linha é uma verificação: esperado × obtido.
-- As comparações com o TP1 usam o DW entregue (dw_aps_sao_carlos.duckdb), aberto só para leitura.
ATTACH IF NOT EXISTS 'dw_aps_sao_carlos.duckdb' AS tp1 (READ_ONLY);

CREATE OR REPLACE TABLE validacao (grupo VARCHAR, verificacao VARCHAR, esperado VARCHAR, obtido VARCHAR, ok BOOLEAN);
CREATE OR REPLACE MACRO checa(g, v, e, o) AS TABLE SELECT g, v, e::VARCHAR, o::VARCHAR, e::VARCHAR = o::VARCHAR;

-- 1. Totais que não deveriam mudar em relação ao TP1
INSERT INTO validacao SELECT * FROM checa('TP1', 'AIHs no escopo do TP1 (processadas 2023–24, sem IDENT 5)',
    (SELECT count(*) FROM tp1.fato_internacao),
    (SELECT count(*) FROM stg_sih WHERE ident <> '5' AND competencia BETWEEN '202301' AND '202412'
        AND (mun_res = '354890' OR mun_mov = '354890')));
INSERT INTO validacao SELECT * FROM checa('TP1', 'Meses com nº de internações de residentes diferente do TP1 (processamento)', 0,
    (WITH a AS (SELECT t.ano_mes::VARCHAR AS c, count(*) AS n FROM tp1.fato_internacao f
                JOIN tp1.dim_tempo t USING (sk_tempo) JOIN tp1.dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
                WHERE l.cod_municipio = '354890' GROUP BY 1),
          b AS (SELECT competencia AS c, count(*) AS n FROM stg_sih WHERE ident <> '5' AND mun_res = '354890'
                AND competencia BETWEEN '202301' AND '202412' GROUP BY 1)
     SELECT count(*) FROM a FULL JOIN b USING (c) WHERE a.n IS DISTINCT FROM b.n));
INSERT INTO validacao SELECT * FROM checa('TP1', 'CIDs com classificação ICSAP diferente do TP1', 0,
    (SELECT count(*) FROM tp1.dim_diagnostico o JOIN dim_diagnostico n USING (cid)
     WHERE o.sk_diagnostico > 0 AND (o.icsap <> n.icsap OR o.grupo_icsap <> n.grupo_icsap)));
INSERT INTO validacao SELECT * FROM checa('TP1', 'Meses × categoria com nº de equipes diferente do TP1', 0,
    (WITH a AS (SELECT t.ano_mes AS c, te.categoria_equipe AS k, count(*) AS n FROM tp1.fato_equipe f
                JOIN tp1.dim_tempo t USING (sk_tempo) JOIN tp1.dim_tipo_equipe te USING (sk_tipo_equipe) GROUP BY ALL),
          b AS (SELECT m.ano::INTEGER * 100 + m.mes AS c, q.categoria_equipe AS k, count(*) AS n FROM fato_equipe_ativa_mensal f
                JOIN dim_mes m USING (sk_mes) JOIN dim_equipe q USING (sk_equipe) GROUP BY ALL)
     SELECT count(*) FROM a FULL JOIN b USING (c, k) WHERE a.n IS DISTINCT FROM b.n));
INSERT INTO validacao SELECT * FROM checa('TP1', 'Meses com qtd. aprovada ou valor aprovado do SIA diferente do TP1', 0,
    (WITH a AS (SELECT t.ano_mes AS c, sum(qtd_aprovada) AS q, sum(valor_aprovado)::DECIMAL(18, 2) AS v
                FROM tp1.fato_producao_ambulatorial JOIN tp1.dim_tempo t USING (sk_tempo) GROUP BY 1),
          b AS (SELECT m.ano::INTEGER * 100 + m.mes AS c, sum(qtd_aprovada) AS q, sum(valor_aprovado)::DECIMAL(18, 2) AS v
                FROM fato_producao_ambulatorial JOIN dim_mes m USING (sk_mes) GROUP BY 1)
     SELECT count(*) FROM a FULL JOIN b USING (c) WHERE a.q IS DISTINCT FROM b.q OR abs(a.v - b.v) > 0.05));

INSERT INTO validacao SELECT * FROM checa('TP1', 'Sexo × faixa etária com nº de AIHs diferente do TP1 (processadas 2023–24)', 0,
    (WITH a AS (SELECT sexo, faixa_etaria, count(*) AS n FROM tp1.fato_internacao JOIN tp1.dim_perfil_paciente USING (sk_perfil)
                GROUP BY ALL),
          b AS (SELECT p.sexo, p.faixa_etaria, count(*) AS n FROM stg_sih s
                JOIN dim_perfil_paciente p ON p.sk_perfil > 0 AND p.sexo = sexo_dw(s.sexo_cod)
                 AND p.idade IS NOT DISTINCT FROM idade_valida(idade_sih(s.idade_valor, s.idade_unidade))
                WHERE s.ident <> '5' AND s.competencia BETWEEN '202301' AND '202412' GROUP BY ALL)
     SELECT count(*) FROM a FULL JOIN b USING (sexo, faixa_etaria) WHERE a.n IS DISTINCT FROM b.n));

-- ICSAP: casos conferidos no texto da Portaria SAS/MS nº 221/2008, inclusive vizinhos que NÃO são ICSAP
INSERT INTO validacao SELECT * FROM checa('Portaria 221/2008', 'Casos com grupo ICSAP diferente do esperado (de 52)', 0,
    (SELECT count(*) FROM (VALUES ('J181', '06'), ('J189', NULL), ('J153', '06'), ('J152', NULL), ('J13', '06'),
        ('I10', '09'), ('I119', '09'), ('I12', NULL), ('I200', '10'), ('I21', NULL), ('I500', '11'), ('J81', '11'),
        ('I64', '12'), ('I61', NULL), ('I62', NULL), ('I68', NULL), ('I694', '12'), ('G459', '12'), ('E119', '13'), ('E149', '13'), ('N390', '15'),
        ('N391', NULL), ('N10', '15'), ('K920', '18'), ('K923', NULL), ('K279', '18'), ('G000', '01'), ('G001', NULL),
        ('A170', '01'), ('A169', '01'), ('A09', '02'), ('E86', '02'), ('D509', '03'), ('D51', NULL), ('H669', '05'),
        ('J029', '05'), ('J459', '07'), ('J449', '08'), ('J22', NULL), ('O230', '19'), ('O24', NULL), ('P350', '19'),
        ('P351', NULL), ('L031', '16'), ('L05', NULL), ('N700', '17'), ('N74', NULL), ('A46', '16'), ('B54', '01'),
        ('B55', NULL), ('E43', '04'), ('E65', NULL)) t (cid, esperado)
     WHERE esperado IS DISTINCT FROM left(grupo_icsap(cid), 2)));

-- 2. Carga completa: nada se perde entre staging e fato
INSERT INTO validacao SELECT * FROM checa('Carga', 'Internações: linhas no fato = linhas no escopo do staging',
    (SELECT count(*) FROM stg_internacao), (SELECT count(*) FROM fato_internacao));
INSERT INTO validacao SELECT * FROM checa('Carga', 'Internações: soma do valor no fato = staging',
    (SELECT sum(val_tot) FROM stg_internacao), (SELECT sum(valor_total) FROM fato_internacao));
INSERT INTO validacao SELECT * FROM checa('Carga', 'SIA: soma da qtd. apresentada no fato = staging',
    (SELECT sum(qtd_apresentada) FROM stg_sia), (SELECT sum(qtd_apresentada) FROM fato_producao_ambulatorial));
INSERT INTO validacao SELECT * FROM checa('Carga', 'Equipes ativas: linhas no fato = staging filtrado',
    (SELECT count(DISTINCT (competencia, id_equipe, cnes)) FROM stg_cnes_ep WHERE competencia BETWEEN '202301' AND '202412'
        AND (dt_desat IS NULL OR dt_desat = 900001 OR dt_desat > competencia::INTEGER)),
    (SELECT count(*) FROM fato_equipe_ativa_mensal));

-- 3. Regras entre tabelas (um CHECK não enxerga outra tabela)
INSERT INTO validacao SELECT * FROM checa('Regras', 'Internações com saída antes da internação', 0,
    (SELECT count(*) FROM fato_internacao f JOIN dim_data i ON i.sk_data = f.sk_data_internacao
     JOIN dim_data s ON s.sk_data = f.sk_data_saida WHERE s.data < i.data));
INSERT INTO validacao SELECT * FROM checa('Regras', 'Diagnósticos cuja categoria está fora do grupo CID', 0,
    (SELECT count(*) FROM dim_diagnostico WHERE grupo_cid_cod <> 'N/I'
        AND categoria_cod NOT BETWEEN left(grupo_cid_cod, 3) AND right(grupo_cid_cod, 3)));
INSERT INTO validacao SELECT * FROM checa('Regras', 'Municípios sem a linha "Bairro não informado"', 0,
    (SELECT count(*) FROM ref_ibge i WHERE NOT EXISTS (SELECT 1 FROM dim_localidade l
        WHERE l.cod_municipio = i.cod_municipio AND l.bairro = 'Bairro não informado')));
INSERT INTO validacao SELECT * FROM checa('Regras', 'dim_mes conforme com dim_data (meses sem correspondente)', 0,
    (SELECT count(*) FROM dim_mes m WHERE sk_mes > 0 AND NOT EXISTS (SELECT 1 FROM dim_data d
        WHERE (d.ano, d.mes, d.nome_mes, d.trimestre, d.semestre) = (m.ano, m.mes, m.nome_mes, m.trimestre, m.semestre))));

-- 4. Fatos no membro 0 ("Não informado"): esperado 0 nas chaves de tempo; nas demais é informativo
INSERT INTO validacao
SELECT 'Membro 0', fato || '.' || chave, '0', n::VARCHAR, CASE WHEN chave LIKE 'sk_data%' OR chave = 'sk_mes' THEN n = 0 END
FROM (
    UNPIVOT (SELECT 'fato_internacao' AS fato, count_if(sk_data_internacao = 0) AS sk_data_internacao,
                    count_if(sk_data_saida = 0) AS sk_data_saida, count_if(sk_estabelecimento = 0) AS sk_estabelecimento,
                    count_if(sk_procedimento = 0) AS sk_procedimento, count_if(sk_diagnostico = 0) AS sk_diagnostico,
                    count_if(sk_perfil = 0) AS sk_perfil, count_if(sk_localidade_residencia = 0) AS sk_localidade,
                    count_if(sk_junk = 0) AS sk_junk FROM fato_internacao)
    ON COLUMNS(* EXCLUDE fato) INTO NAME chave VALUE n
    UNION ALL
    UNPIVOT (SELECT 'fato_producao_ambulatorial' AS fato, count_if(sk_mes = 0) AS sk_mes,
                    count_if(sk_estabelecimento = 0) AS sk_estabelecimento, count_if(sk_procedimento = 0) AS sk_procedimento,
                    count_if(sk_perfil = 0) AS sk_perfil, count_if(sk_localidade_residencia = 0) AS sk_localidade,
                    count_if(sk_cbo = 0) AS sk_cbo FROM fato_producao_ambulatorial)
    ON COLUMNS(* EXCLUDE fato) INTO NAME chave VALUE n
    UNION ALL
    UNPIVOT (SELECT 'fato_equipe_ativa_mensal' AS fato, count_if(sk_mes = 0) AS sk_mes, count_if(sk_equipe = 0) AS sk_equipe,
                    count_if(sk_estabelecimento = 0) AS sk_estabelecimento FROM fato_equipe_ativa_mensal)
    ON COLUMNS(* EXCLUDE fato) INTO NAME chave VALUE n);

-- 5. Informativos (sem esperado): efeito da troca para a data de internação e preenchimento do bairro
INSERT INTO validacao
SELECT 'Informativo', 'Internações de residentes em ' || ano || ' (data de internação)', NULL, n::VARCHAR, NULL
FROM (SELECT d.ano, count(*) AS n FROM fato_internacao f JOIN dim_data d ON d.sk_data = f.sk_data_internacao
      JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia WHERE l.cod_municipio = '354890' GROUP BY 1);
INSERT INTO validacao
SELECT 'Informativo', 'Residentes internados em 2023–24 com bairro identificado (%)', NULL,
       round(100.0 * count_if(l.bairro NOT IN ('Bairro não informado', 'Outros bairros')) / count(*), 1)::VARCHAR, NULL
FROM fato_internacao f JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia WHERE l.cod_municipio = '354890';
INSERT INTO validacao
SELECT 'Informativo', 'Residentes internados em 2023–24 em "Outros bairros" (%)', NULL,
       round(100.0 * count_if(l.bairro = 'Outros bairros') / count(*), 1)::VARCHAR, NULL
FROM fato_internacao f JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia WHERE l.cod_municipio = '354890';

DETACH tp1;
SELECT * FROM validacao;
