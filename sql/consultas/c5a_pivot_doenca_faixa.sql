-- Consulta 5 (pivot), visão 1: linhas = doença (top 10 categorias da CID-10 entre as ICSAP), colunas = faixa etária
-- Pergunta: como as ICSAP de residentes de São Carlos internados em 2023 e 2024 se distribuem entre as principais
-- doenças e as faixas etárias?
WITH base AS (
    SELECT g.categoria_cod || ' ' || g.categoria AS doenca, p.faixa_etaria, f.qtd_internacoes
    FROM fato_internacao f
    JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
    JOIN dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
    JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
    WHERE g.icsap = 'Sim' AND l.cod_municipio = '354890'),
top10 AS (SELECT doenca FROM base GROUP BY 1 ORDER BY SUM(qtd_internacoes) DESC, 1 LIMIT 10)
PIVOT (SELECT * FROM base WHERE doenca IN (SELECT doenca FROM top10))
ON faixa_etaria IN ('00-04', '05-09', '10-14', '15-19', '20-39', '40-59', '60-69', '70-79', '80+', 'Ignorada')
USING COALESCE(SUM(qtd_internacoes), 0)
ORDER BY doenca;
