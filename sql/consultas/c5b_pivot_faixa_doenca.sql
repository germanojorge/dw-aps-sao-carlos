-- Consulta 5 (pivot), visão 2: os mesmos dados com os eixos trocados (linhas = faixa etária, colunas = doença)
WITH base AS (
    SELECT g.categoria_cod || ' ' || g.categoria AS doenca, p.faixa_etaria, f.qtd_internacoes
    FROM fato_internacao f
    JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
    JOIN dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
    JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
    WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'),
top10 AS (SELECT doenca FROM base GROUP BY 1 ORDER BY SUM(qtd_internacoes) DESC, 1 LIMIT 10)
PIVOT (SELECT * FROM base WHERE doenca IN (SELECT doenca FROM top10))
ON doenca
USING COALESCE(SUM(qtd_internacoes), 0)
ORDER BY faixa_etaria;
