-- Consulta 3 (drill-down nos procedimentos), nível 1: grupo SIGTAP
-- Pergunta: que tipos de procedimento ambulatorial os estabelecimentos de São Carlos mais realizaram em 2023 e 2024
-- (quantidade aprovada e valor aprovado, pelo mês de processamento do SIA)?
SELECT p.grupo_cod, p.grupo, SUM(f.qtd_aprovada) AS qtd_aprovada, SUM(f.valor_aprovado) AS valor_aprovado,
       ROUND(100.0 * SUM(f.qtd_aprovada) / SUM(SUM(f.qtd_aprovada)) OVER (), 1) AS pct_qtd
FROM fato_producao_ambulatorial f
JOIN dim_procedimento p ON p.sk_procedimento = f.sk_procedimento
JOIN dim_estabelecimento e ON e.sk_estabelecimento = f.sk_estabelecimento
WHERE e.cod_municipio = '354890'
GROUP BY ALL
ORDER BY qtd_aprovada DESC;
