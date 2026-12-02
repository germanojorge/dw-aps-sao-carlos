-- Consulta 3, nível 4: os 10 procedimentos com maior quantidade aprovada na forma de organização principal
WITH grupo AS (SELECT p.grupo_cod FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890' GROUP BY 1 ORDER BY SUM(f.qtd_aprovada) DESC LIMIT 1),
subgrupo AS (SELECT p.subgrupo_cod FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890' AND p.grupo_cod = (SELECT grupo_cod FROM grupo)
             GROUP BY 1 ORDER BY SUM(f.qtd_aprovada) DESC LIMIT 1),
forma AS (SELECT p.forma_organizacao_cod FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890' AND p.subgrupo_cod = (SELECT subgrupo_cod FROM subgrupo)
          GROUP BY 1 ORDER BY SUM(f.qtd_aprovada) DESC LIMIT 1)
SELECT p.forma_organizacao, p.cod_procedimento, p.procedimento, SUM(f.qtd_aprovada) AS qtd_aprovada,
       SUM(f.valor_aprovado) AS valor_aprovado
FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890'
  AND p.forma_organizacao_cod = (SELECT forma_organizacao_cod FROM forma)
GROUP BY ALL
ORDER BY qtd_aprovada DESC
LIMIT 10;
