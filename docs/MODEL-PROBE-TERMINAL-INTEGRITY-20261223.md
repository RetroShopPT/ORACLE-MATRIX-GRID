# Integridade de evidência terminal e retoma — 23/12/2026

## Problema reproduzido

A validação estrita do protocolo 4 verificava o prefixo SQLite, identidade,
cobertura e residência GPU. Contudo, a retoma e o comparador podiam admitir
linhas internamente contraditórias: `stop`/completude incompatíveis, diagnóstico
incompatível, erro de transporte ao lado de pontuação, tempo total ausente
ou TTFT superior ao tempo total. Isto é um erro de validação de evidência,
não uma demonstração de corrupção de resultados reais.

A reprodução usou exclusivamente fixtures públicas sintéticas. Partiu de
um prefixo válido de um caso, alterou exatamente um invariante na cópia
SQLite e tentou retomar pelo mesmo probe; repetiu a mutação num relatório
completo com o mesmo conjunto. Na referência, as cinco variantes foram
admitidas pela retoma e pelo comparador. Uma sexta testemunha mostrou que
um relatório retomado com tempos reintroduzidos ainda era comparável
para precisão, embora a latência não fosse agregada.

## Alteração experimental

A validação de linhas do protocolo 4 passa a ser comum à leitura/escrita
do checkpoint e ao comparador. Exige coerência entre conclusão, razão
terminal e diagnóstico; não admite erros de transporte numa linha
pontuada. Valida total e TTFT quando há uma sessão de medição; exige
redação de tempos num relatório de múltiplas sessões. Uma resposta
terminal vazia ou interrompida pelo limite continua a ser uma observação
válida, não uma resposta correta. Não altera prompts, conjunto congelado,
parâmetros, modelo, política de recursos, esquema SQLite ou protocolo.
Protocolos anteriores permanecem compatíveis. Não é uma assinatura
criptográfica do resultado nem uma atestação de inferência.

## Resultados

| Teste no mesmo percurso | Referência | Candidato |
|---|---:|---:|
| Prefixos contraditórios rejeitados antes de novo pedido | 0/5 | 5/5 |
| Relatórios contraditórios rejeitados | 0/5 | 5/5 |
| Relatório multissessão com tempo reintroduzido rejeitado | 0/1 | 1/1 |
| Retoma do prefixo válido | 24/24 | 24/24 |
| Teste de resposta vazia/limite válido | aprovado | aprovado |
| Regressões existentes | 106/106 | 106/106 |
| Suite incluindo 4 novos grupos | 11 falhas de testemunha | 110/110 |

Python 3.12.16 em sandbox isolado, SQLite e transporte simulado; sem
pedidos de inferência, sem dados privados. Autoteste do comparador: 8/8
grupos. Não mede latência real nem comprova recuperação após reinício
físico. Os 11 casos negativos são testes de integridade, não 11 exercícios
de treino nem ganho de precisão.

## Estado real e próximo passo

A avaliação DeepSeek-R1 8B foi diferida antes de adquirir lease ou enviar
pedidos: disponibilidade GPU inferior ao limite de admissão e utilização
acima do limite no instante do preflight. Não se alteraram as regras, não
se fez novo pedido nem se promoveu modelo. A referência Qwen existente
(4/24 exatas, 24/24 terminações stop, 20 wrong_integer) apresenta total
presente e TTFT não superior ao total em 24/24 linhas, por leitura
agregada apenas. Não se executou o novo comparador sobre a referência
privada; isto fica pendente junto com a execução Windows em staging.

A hipótese de integridade foi testada independentemente para não atrasar
a entrega de uma avaliação fiável. Retomar a candidatura DeepSeek no
próximo ciclo elegível após verificação de identidade integral, lease e
gates; aplicar esta validação apenas em staging verificado. Nenhuma
alteração em produção ou promoção automática.
