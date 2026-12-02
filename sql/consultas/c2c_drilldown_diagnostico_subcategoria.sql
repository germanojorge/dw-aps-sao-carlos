-- Consulta 2, nível 3: subcategorias da CID-10 dentro da categoria com mais internações do grupo principal
WITH grupo AS (
    SELECT g.grupo_icsap FROM fato_internacao f
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
    GROUP BY 1 ORDER BY SUM(f.qtd_internacoes) DESC LIMIT 1),
categoria AS (
    SELECT g.categoria_cod FROM fato_internacao f
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890' AND g.grupo_icsap = (SELECT grupo_icsap FROM grupo)
    GROUP BY 1 ORDER BY SUM(f.qtd_internacoes) DESC LIMIT 1)
SELECT g.categoria_cod, g.cid, g.subcategoria, SUM(f.qtd_internacoes) AS internacoes,
       ROUND(100.0 * SUM(f.qtd_internacoes) / SUM(SUM(f.qtd_internacoes)) OVER (), 1) AS pct_da_categoria
FROM fato_internacao f
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
  AND g.categoria_cod = (SELECT categoria_cod FROM categoria)
GROUP BY ALL
ORDER BY internacoes DESC;
