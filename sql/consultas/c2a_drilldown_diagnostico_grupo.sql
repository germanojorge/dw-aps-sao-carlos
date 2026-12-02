-- Consulta 2 (drill-down no diagnóstico), nível 1: grupo ICSAP
-- Pergunta: entre as ICSAP de residentes de São Carlos internados em 2023 e 2024, quais grupos de condições mais pesam?
SELECT g.grupo_icsap, SUM(f.qtd_internacoes) AS internacoes,
       ROUND(100.0 * SUM(f.qtd_internacoes) / SUM(SUM(f.qtd_internacoes)) OVER (), 1) AS pct
FROM fato_internacao f
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
GROUP BY g.grupo_icsap
ORDER BY internacoes DESC;
