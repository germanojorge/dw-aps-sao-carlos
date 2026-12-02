-- Consulta 8 (slice: ICSAP = Sim ou Não)
-- Pergunta: entre as internações de residentes de São Carlos em 2023 e 2024 (data da internação),
-- quanto custaram as internações sensíveis à atenção primária, com que frequência terminaram em
-- óbito ou usaram UTI, e qual a mediana de permanência, em comparação com as demais internações?
-- O recorte (residência e período) é comum; o slice é o valor de icsap. As medidas já estavam no
-- fato (valor_total, dias_permanencia) e na tabela bugiganga (óbito, UTI). Isto não identifica a equipe.
SELECT g.icsap,
       SUM(f.qtd_internacoes)::INTEGER AS internacoes,
       ROUND(SUM(f.valor_total), 2) AS valor_total_reais,
       ROUND(SUM(f.valor_total) / SUM(f.qtd_internacoes), 2) AS valor_medio_reais,
       SUM(f.qtd_internacoes) FILTER (WHERE j.obito = 'Sim')::INTEGER AS obitos,
       ROUND(100.0 * SUM(f.qtd_internacoes) FILTER (WHERE j.obito = 'Sim') / SUM(f.qtd_internacoes), 1) AS pct_obito,
       SUM(f.qtd_internacoes) FILTER (WHERE j.uti = 'Sim')::INTEGER AS com_uti,
       ROUND(100.0 * SUM(f.qtd_internacoes) FILTER (WHERE j.uti = 'Sim') / SUM(f.qtd_internacoes), 1) AS pct_uti,
       MEDIAN(f.dias_permanencia) AS mediana_dias
FROM fato_internacao f
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
JOIN dim_junk_internacao j ON j.sk_junk = f.sk_junk
WHERE l.cod_municipio = '354890' AND d.ano IN (2023, 2024)
GROUP BY g.icsap
ORDER BY g.icsap DESC;
