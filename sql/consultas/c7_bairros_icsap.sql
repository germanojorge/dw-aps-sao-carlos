-- Consulta 7 (extra; slice por território)
-- Pergunta: em quais bairros de São Carlos moram as pessoas com mais internações sensíveis à atenção primária
-- (residentes, internações de 2023 e 2024) e que parte das internações de cada bairro era evitável?
-- Medida: contagem de ICSAP (não é taxa: o IBGE não publica população por bairro para São Carlos)
-- e % de ICSAP entre todas as internações do bairro, que não depende do tamanho do bairro.
SELECT l.bairro,
       SUM(f.qtd_internacoes) FILTER (WHERE g.icsap = 'Sim') AS internacoes_icsap,
       SUM(f.qtd_internacoes) AS internacoes_total,
       ROUND(100.0 * SUM(f.qtd_internacoes) FILTER (WHERE g.icsap = 'Sim') / SUM(f.qtd_internacoes), 1) AS pct_icsap,
       (SELECT ROUND(100.0 * count_if(g2.icsap = 'Sim') / count(*), 1)      -- referência: todos os residentes
        FROM fato_internacao f2
        JOIN dim_diagnostico g2 ON g2.sk_diagnostico = f2.sk_diagnostico
        JOIN dim_localidade l2 ON l2.sk_localidade = f2.sk_localidade_residencia
        WHERE l2.cod_municipio = '354890') AS pct_icsap_cidade
FROM fato_internacao f
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE l.cod_municipio = '354890' AND l.bairro NOT IN ('Bairro não informado', 'Outros bairros')
GROUP BY l.bairro
ORDER BY internacoes_icsap DESC
LIMIT 15;
