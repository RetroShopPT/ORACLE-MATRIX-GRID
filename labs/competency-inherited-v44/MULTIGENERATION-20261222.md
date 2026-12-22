# M68K v44 — auditoria multigeração (22/12/2026)

Hipótese: uma avaliação independente de um adaptador herdado não pode excluir
apenas os dados do filho e do pai imediato. Há candidatos experimentais com
cinco gerações conhecidas. O verificador anterior rejeita conservadoramente
uma cadeia com mais de dois elementos; não deve ser relaxado sem verificar
todos os antepassados.

A proposta é um helper separado, apenas de leitura. Verifica a impressão
digital de cada relatório, os dois artefactos do adaptador, a ligação ao pai,
a identidade do modelo/currículo/banco, a ausência de replay, a unicidade dos
shards, o limite de profundidade e a avaliação anterior fixada na raiz.
A regeneração dos splits deve usar a função existente verified_batch do
ambiente autorizado. A exclusão considera treino, validação e teste em
todos os antepassados. Não equivale a uma auditoria da exposição do modelo-base.

## Resultados reproduzíveis

`python -B -m unittest -v test_lineage test_multigeneration` a partir deste
diretório: 22/22 testes (8 anteriores + 14 adicionais), tanto no ambiente
isolado de desenvolvimento como no Linux local (testes diretos sob os locks
existentes, não jobs GRID). No cenário sintético de cinco gerações, referência
rejeita a profundidade; candidato verifica 5/5 e fornece 500/500 chaves
distintas de exclusão (80+10+10 por geração). Caso de duas gerações continua
a funcionar. Modificações intermédias de relatório/artefacto, shard repetido,
currículo incompatível, profundidade excessiva, proveniência ausente,
referência anterior incompatível, lote incompleto e operando desconhecido
são rejeitados. Não comparar latência deste teste com latência de inferência.

## Limites e próxima etapa

O candidato real tem cinco relatórios encadeados observados, mas dois pedidos
de aquisição do lock Windows não foram concedidos: não foi verificado
integralmente nem foram regenerados os lotes reais nesta execução.
Nenhum holdout foi congelado, avaliado ou admitido. Mantém-se o comportamento
conservador do verificador anterior e todos os gates ativos.

Depois de obter lease e margem, reproduzir o caso real no mesmo percurso.
Regenerar e verificar todos os splits, excluir operandos de todos os
antepassados, prática e avaliações anteriores, excluir prompts exatos dos
bancos autorizados, confirmar a referência C e congelar um conjunto novo e
um subconjunto de regressão. Comparar pai imediato e filho no mesmo percurso
e configuração de inferência, sem usar ferramentas na pontuação do modelo.
Nenhuma promoção, treino, alteração de routing ou publicação de dados
de avaliação. A função de exclusão é uma etapa preparatória, não um gate
de admissão autónomo.
