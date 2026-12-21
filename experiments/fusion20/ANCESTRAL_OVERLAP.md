# Separação cumulativa de treino e avaliação — 21/12/2026

## Hipótese única

A comparação literal de perguntas não é suficiente para certificar independência de um lote quando o modelo herda um adaptador. O auditor soma o treino atual, os dados documentados dos ascendentes e as avaliações anteriores usadas na seleção de adaptadores. A validação atual também é considerada exposição para o teste atual.

No WINDOWS-01 foram reconstruídos **10 relatórios reais herdados e concluídos após a instalação da proveniência** (34 execuções concluídas observadas; nenhum destes dez candidatos foi aceite). Os SHA-256 registados do banco, do lote e dos três conjuntos foram conferidos, assim como os hashes do relatório, pesos e configuração do ascendente explícito. Todos tinham um único ascendente verificável, seguido de um relatório legado sem cadeia explícita; por isso a história completa permanece desconhecida. Não se inferiu nenhum elo por ordem temporal.

## Referência e comparação no mesmo percurso

| Escopo | Relatórios | Linhas de validação/teste | Coincidências literais | Coincidências por projeção |
|---|---:|---:|---:|---:|
| ARM64 v45 tradução | 4 | 80 | 0 | 51 |
| M68K v44 | 4 | 80 | 0 | 3 |
| C e ARM64 v42 | 2 | 40 | 0 | 2 |
| Total | 10 | 200 | 0 | 56 |

7/10 relatórios ficaram sinalizados como avaliação com sobreposição conhecida; 3/10 mantêm estado desconhecido. Para ARM64 v45, 46/80 linhas têm equivalente no treino do ascendente imediato: 27/40 na validação e 19/40 no teste. Há também exposição através das avaliações anteriores e do treino do próprio lote. As contagens de origem podem sobrepor-se; os totais por coluna não devem ser somados.

O teste literal marcava zero em todos os lotes, mesmo quando mudam apenas a ordem das opções ou os valores de registos irrelevantes à instrução pedida para **todos** os valores. A chave de projeção v45 conserva a família de CPU, operação, tipo de questão e conjunto de opções, ignorando só a ordem das opções e os operandos que a própria pergunta declara irrelevantes. Para execução, conserva os operandos relevantes ao resultado; as formas v42/M68K suportadas conservam parâmetros e bits efetivamente lidos. Uma chave desconhecida não é considerada disjunta. Estes são equivalentes segundo regras restritas, não uma prova de equivalência semântica geral.

Todas as 200 linhas-alvo e as 3.700 exposições contabilizadas foram reconhecidas pelas regras. A segunda passagem verificou a coerência dos rótulos esperados de todos os pares projetados, convertendo números de opções em instruções antes de comparar: 0 conflitos, 0 rótulos desconhecidos. Esta consistência não demonstra que o modelo aprendeu nem substitui um compilador/referência independente.

## Validação, segurança e operação

- 15 novos testes unitários, 30/30 no conjunto com os testes de proveniência anteriores, incluindo ordem de opções, valores irrelevantes, diferenças de CPU/operação, conflitos de rótulos, ascendência alterada, divergência do fingerprint de lote e estado desconhecido.
- Auditor isolado e apenas de leitura, com artefactos reais locais; não altera worker, catálogo, pesos, conjuntos ou serviços. Não publica relatórios, hashes de dados nem perguntas dos lotes reais. A primeira passagem foi preservada antes da extensão que confere rótulos.
- Fila de prática preservada: 30 M68K e 30 ARM64. Sem coincidências literais/projetadas com os conjuntos recuperados neste ciclo (cobertura parcial da história; não é certificação de independência). Sem arquivo, ingestão ou promoção.
- Agendador local de dez minutos continua com resultado operacional 0 e IgnoreNew; o ciclo mais recente observado adiou por lock ocupado, sem interromper os treinos. Continua dependente de sessão interativa. A simulação NATS indicou recuperação e rejeição de duplicado tardio, não qualidade do modelo.
- Não houve novo fine-tuning, benchmark de latência nem prova de melhoria de precisão neste ciclo.

## Próxima hipótese

Criar avaliação ARM64 v45 agrupada por identidade semântica da questão, em vez de separar variantes pelo número da linha. Reservar grupos inteiros antes de gerar opções e recusar exercícios equivalentes a qualquer conjunto de treino ou seleção documentado. Para a cadeia legada, avaliar um candidato **fresco** com um holdout pré-registado, separado e verificado; não comparar candidatos herdados como se fossem independentes. Só depois de ter esse conjunto validado, medir referência e candidato no mesmo percurso, sem promover modelos.
