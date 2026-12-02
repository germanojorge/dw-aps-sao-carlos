-- Consulta 6 (drill-across: fato_equipe_ativa_mensal × fato_internacao, pelo mês conforme)
-- Pergunta: mês a mês em 2023 e 2024, quantas equipes de Saúde da Família (eSF) e de Atenção Primária (eAP) estavam
-- ativas em São Carlos, qual a cobertura estimada (equipes × 3.500 pessoas ÷ população do Censo 2022) e qual a taxa
-- de ICSAP de residentes por 10 mil habitantes?
-- 3.500 pessoas por eSF: Nota Técnica nº 2/2025-SAPS/MS (o mesmo parâmetro da NT 301/2022).
-- O teto eSF+eAP conta cada equipe tipo 76 como uma eSF. A nota oficial reduz a eAP para 1.750 (20 h)
-- ou 2.625 (30 h). O CNES usado aqui não traz essa carga horária, então o teto não é o número do e-Gestor.
-- Cada fato é agregado separadamente por (ano, mês) e só depois os resultados são juntados.
-- A produção ambulatorial (3ª estrela) não entra: a produção da APS vai para o SISAB, não para o SIA.
WITH pop AS (
    SELECT populacao_municipio_2022 AS populacao FROM dim_localidade
    WHERE cod_municipio = '354890' AND bairro = 'Bairro não informado'),
oferta AS (
    SELECT m.ano, m.mes,
           COUNT(*) FILTER (WHERE q.categoria_equipe = 'Saúde da Família') AS equipes_esf,
           COUNT(*) FILTER (WHERE q.categoria_equipe = 'Atenção Primária' AND q.tipo_equipe_cod = '76') AS equipes_eap
    FROM fato_equipe_ativa_mensal f
    JOIN dim_mes m ON m.sk_mes = f.sk_mes
    JOIN dim_equipe q ON q.sk_equipe = f.sk_equipe
    JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
    WHERE e.cod_municipio = '354890'
    GROUP BY m.ano, m.mes),
demanda AS (
    SELECT d.ano, d.mes, SUM(f.qtd_internacoes) AS internacoes_icsap
    FROM fato_internacao f
    JOIN dim_data d ON d.sk_data = f.sk_data_internacao
    JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
    JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
    WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
    GROUP BY d.ano, d.mes)
SELECT ano, mes, o.equipes_esf, o.equipes_eap,
       ROUND(LEAST(100, 100.0 * o.equipes_esf * 3500 / pop.populacao), 1) AS cobertura_esf_pct,
       ROUND(LEAST(100, 100.0 * (o.equipes_esf + o.equipes_eap) * 3500 / pop.populacao), 1) AS cobertura_esf_eap_pct,
       i.internacoes_icsap,
       ROUND(10000.0 * i.internacoes_icsap / pop.populacao, 2) AS icsap_por_10mil
FROM oferta o
FULL JOIN demanda i USING (ano, mes)
CROSS JOIN pop
ORDER BY ano, mes;
