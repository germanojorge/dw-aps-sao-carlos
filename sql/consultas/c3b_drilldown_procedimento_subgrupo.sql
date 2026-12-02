-- Consulta 3, nível 2: subgrupos do grupo com maior quantidade aprovada
WITH grupo AS (SELECT p.grupo_cod FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890' GROUP BY 1 ORDER BY SUM(f.qtd_aprovada) DESC LIMIT 1)
SELECT p.grupo, p.subgrupo_cod, p.subgrupo, SUM(f.qtd_aprovada) AS qtd_aprovada, SUM(f.valor_aprovado) AS valor_aprovado
FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890'
  AND p.grupo_cod = (SELECT grupo_cod FROM grupo)
GROUP BY ALL
ORDER BY qtd_aprovada DESC;
