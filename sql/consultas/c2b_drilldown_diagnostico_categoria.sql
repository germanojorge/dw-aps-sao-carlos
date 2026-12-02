-- Consulta 2, nível 2: categorias da CID-10 dentro do grupo ICSAP com mais internações
-- (o grupo principal é escolhido pela subconsulta, não fixado à mão). O nível seguinte (subcategoria) não é
-- mostrado: a categoria principal, I64, não tem subcategorias na CID-10.
WITH principal AS (
    SELECT g.grupo_icsap FROM fato_internacao f
    JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
    JOIN dim_data d ON d.sk_data = f.sk_data_internacao
    JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
    WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
    GROUP BY 1 ORDER BY SUM(f.qtd_internacoes) DESC LIMIT 1)
SELECT g.grupo_icsap, g.categoria_cod, g.categoria, SUM(f.qtd_internacoes) AS internacoes,
       ROUND(100.0 * SUM(f.qtd_internacoes) / SUM(SUM(f.qtd_internacoes)) OVER (), 1) AS pct_do_grupo
FROM fato_internacao f
JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
JOIN dim_data d ON d.sk_data = f.sk_data_internacao
JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'
  AND g.grupo_icsap = (SELECT grupo_icsap FROM principal)
GROUP BY ALL
ORDER BY internacoes DESC;
