-- Consulta 4 (slice and dice)
-- Pergunta: em 2024 (data de internação), entre residentes de São Carlos com 60 anos ou mais (Estatuto da Pessoa
-- Idosa), quais diagnósticos principais (categoria da CID-10) mais causaram ICSAP, separando homens e mulheres,
-- e qual a média de dias de permanência?
-- Slice: ano = 2024. Dice: ciclo de vida = Idoso, ICSAP = Sim, sexo ∈ {M, F}, residência = São Carlos.
WITH recorte AS (
    SELECT g.categoria_cod, g.categoria, p.sexo_desc, f.qtd_internacoes, f.dias_permanencia
    FROM fato_internacao f
    JOIN dim_data d ON d.sk_data = f.sk_data_internacao
    JOIN dim_diagnostico g ON g.sk_diagnostico = f.sk_diagnostico
    JOIN dim_perfil_paciente p ON p.sk_perfil = f.sk_perfil
    JOIN dim_localidade l ON l.sk_localidade = f.sk_localidade_residencia
    WHERE d.ano = 2024 AND p.ciclo_vida = 'Idoso' AND g.icsap = 'Sim' AND p.sexo IN ('M', 'F')
      AND l.cod_municipio = '354890'),
top10 AS (SELECT categoria_cod, SUM(qtd_internacoes) AS total FROM recorte
          GROUP BY 1 ORDER BY total DESC, 1 LIMIT 10)
SELECT r.categoria_cod, r.categoria, r.sexo_desc AS sexo, SUM(r.qtd_internacoes) AS internacoes,
       ROUND(SUM(r.dias_permanencia) / SUM(r.qtd_internacoes), 1) AS media_dias_permanencia
FROM recorte r
JOIN top10 t USING (categoria_cod)
GROUP BY r.categoria_cod, r.categoria, r.sexo_desc, t.total
ORDER BY t.total DESC, r.categoria_cod, sexo;
