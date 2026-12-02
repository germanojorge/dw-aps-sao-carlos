-- Consulta 1 (roll-up no tempo: mês → trimestre → ano)
-- Pergunta: quantas internações por condições sensíveis à atenção primária (ICSAP, Portaria SAS/MS nº 221/2008)
-- tiveram os residentes de São Carlos, pela data de internação, em cada mês de 2023 e 2024, e como esse total
-- se agrega por trimestre e por ano?
-- Medida: nº de internações (SUM de qtd_internacoes). Causa = diagnóstico principal da AIH.
SELECT CASE GROUPING(d.ano, d.trimestre, d.mes)
            WHEN 0 THEN 'mês' WHEN 1 THEN 'trimestre' WHEN 3 THEN 'ano' ELSE 'total' END AS nivel,
       d.ano, d.trimestre, d.mes, d.nome_mes,
       SUM(f.qtd_internacoes) AS internacoes_icsap
FROM fato_internacao f
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
GROUP BY ROLLUP (d.ano, d.trimestre, (d.mes, d.nome_mes))
ORDER BY d.ano NULLS LAST, d.trimestre NULLS LAST, d.mes NULLS LAST;
