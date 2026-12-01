-- Povoamento dos fatos. Cada código é resolvido para a chave artificial com LEFT JOIN;
-- código não encontrado vai para o membro 0 (COALESCE(sk, 0)), para nenhum fato se perder.

-- ---------- fato_equipe_ativa_mensal ----------
-- Ativa no mês = sem data de desativação, com 900001 ("nunca desativada") ou desativada depois da competência.
INSERT INTO fato_equipe_ativa_mensal
SELECT DISTINCT coalesce(m.sk_mes, 0), coalesce(q.sk_equipe, 0), coalesce(e.sk_estabelecimento, 0)
FROM stg_cnes_ep f
LEFT JOIN dim_mes m ON m.ano = f.competencia[1:4]::INTEGER AND m.mes = f.competencia[5:6]::INTEGER
LEFT JOIN dim_equipe q ON q.id_equipe = f.id_equipe
LEFT JOIN dim_estabelecimento e ON e.cnes = f.cnes
WHERE f.competencia BETWEEN '202301' AND '202412'
  AND (f.dt_desat IS NULL OR f.dt_desat = 900001 OR f.dt_desat > f.competencia::INTEGER);

-- ---------- fato_internacao ----------
INSERT INTO fato_internacao
SELECT i.id_internacao, coalesce(di.sk_data, 0), coalesce(ds.sk_data, 0), coalesce(e.sk_estabelecimento, 0),
       coalesce(p.sk_procedimento, 0), coalesce(d.sk_diagnostico, 0), coalesce(pp.sk_perfil, 0),
       coalesce(l.sk_localidade, 0), coalesce(j.sk_junk, 0),
       1, coalesce(i.dias_perm, 0), coalesce(i.val_tot, 0)
FROM stg_internacao i
LEFT JOIN dim_data di ON di.data = i.dt_inter
LEFT JOIN dim_data ds ON ds.data = i.dt_saida
LEFT JOIN dim_estabelecimento e ON e.cnes = i.cnes
LEFT JOIN dim_procedimento p ON p.cod_procedimento = i.cod_proc
LEFT JOIN dim_diagnostico d ON d.cid = i.cid
LEFT JOIN dim_perfil_paciente pp ON pp.sk_perfil > 0 AND pp.sexo = sexo_dw(i.sexo_cod)
     AND pp.idade IS NOT DISTINCT FROM idade_valida(idade_sih(i.idade_valor, i.idade_unidade))
LEFT JOIN dim_localidade l ON l.cod_municipio = i.mun_res
     AND l.bairro = CASE WHEN i.mun_res = '354890' THEN coalesce(i.bairro_res, 'Bairro não informado')
                         ELSE 'Bairro não informado' END
LEFT JOIN dim_junk_internacao j ON j.carater_atendimento = junk_carater(i.car_int)
     AND j.obito = junk_obito(i.morte) AND j.uti = junk_uti(i.uti_dias);

-- ---------- fato_producao_ambulatorial ----------
-- O SIA já vem parcialmente agregado: soma as linhas que caem nas mesmas chaves.
-- Residência: o SIA só tem o município, então aponta para "Bairro não informado".
INSERT INTO fato_producao_ambulatorial
SELECT coalesce(m.sk_mes, 0), coalesce(e.sk_estabelecimento, 0), coalesce(p.sk_procedimento, 0),
       coalesce(pp.sk_perfil, 0), coalesce(l.sk_localidade, 0), coalesce(c.sk_cbo, 0),
       sum(s.qtd_apresentada), sum(s.qtd_aprovada), sum(s.valor_apresentado), sum(s.valor_aprovado)
FROM stg_sia s
LEFT JOIN dim_mes m ON m.ano = s.competencia[1:4]::INTEGER AND m.mes = s.competencia[5:6]::INTEGER
LEFT JOIN dim_estabelecimento e ON e.cnes = s.cnes
LEFT JOIN dim_procedimento p ON p.cod_procedimento = s.cod_proc
LEFT JOIN dim_perfil_paciente pp ON pp.sk_perfil > 0 AND pp.sexo = sexo_dw(s.sexo_cod)
     AND pp.idade IS NOT DISTINCT FROM idade_valida(s.idade)
LEFT JOIN dim_localidade l ON l.cod_municipio = s.mun_res AND l.bairro = 'Bairro não informado'
LEFT JOIN dim_cbo c ON c.cbo = s.cbo
GROUP BY ALL;
