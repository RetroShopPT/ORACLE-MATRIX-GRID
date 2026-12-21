# ARM64 v45 — pré-registo de avaliação por grupos, 21/12/2026

## Hipótese única e referência

A separação por número da linha permite que variantes da mesma operação apareçam em treino e avaliação. A alternativa reserva operações-fonte M68K inteiras, através das seis famílias de CPU, dos operandos, das variantes de opções e dos dois tipos de questão (seleção/execução).

Construiu-se um conjunto sintético autónomo de 200 linhas (20 por operação). No WINDOWS-01, a referência e a candidata partilharam **exatamente as mesmas 200 linhas e o mesmo volume 120/40/40**; só mudou o método de atribuição de conjuntos.

| Métrica de exposição da avaliação ao treino/seleção anteriores | Por linhas | Por grupos |
|---|---:|---:|
| Validação: operação-fonte já presente | 40/40 | 0/40 |
| Teste: operação-fonte já presente | 40/40 | 0/40 |
| Validação: equivalência projetada | 18/40 | 0/40 |
| Teste: equivalência projetada | 17/40 | 0/40 |
| Coincidência literal total | 0/80 | 0/80 |

A deduplicação **dentro** dos grupos, sem alterar a atribuição, eliminou as variantes equivalentes. O conjunto final foi congelado em três ficheiros independentes: 84 treino, 28 validação, 28 teste, com 6/2/2 operações-fonte, respetivamente. Cada operação tem seis perguntas de seleção e oito execuções únicas. Os grupos foram definidos antes de qualquer avaliação do modelo. O teste reserva EOR.L e EXT.L; a validação, SUB.L e MOVE.W. O conjunto de treino não contém essas operações como alvo correto, embora as instruções possam aparecer como distratores.

## Verificação do conjunto e referência independente

- 12 novos testes; 42/42 testes totais da experiência de proveniência/overlap/agrupamento.
- Referência C11 compilada com o LLVM/Clang local: 458 pares de entradas (limites, aleatórios e entradas dos exercícios), 4.580 comparações de resultados M68K/ARM64/Python, 90/90 pares de instruções distintas com contraexemplo, 120/120 rótulos de seleção e 80/80 de execução verificados. É uma verificação finita dos resultados sem flags; não é execução num CPU ARM64, prova exaustiva ou validação de ciclos.
- 140 linhas finais sem coincidências literais ou por projeção, incluindo a projeção numérica sem o prefixo de CPU, perante 30.000 linhas do catálogo v45 existente, 200 linhas da cadeia de exposição documentada do candidato acabado de aceitar e 60 linhas de prática. Todos os elementos foram reconhecidos. As novas opções de seleção diferem das opções fixas do catálogo antigo, mas a operação subjacente continua conhecida: isto não torna um adaptador legado independente.
- O candidato recém-aceite localmente tinha validação 5/10→6/10 e teste 3/10→5/10, sem regressões nas métricas internas. O relatório e o ascendente explícito foram conferidos; a cadeia mais antiga continua desconhecida. Não se executou novamente esse modelo nem se atribuiu o ganho a generalização independente.

## Pré-registo isolado e próximo ensaio

O manifesto local contém hashes dos três conjuntos, do gerador e da referência; a leitura de verificação voltou a aprovar todos os conjuntos. Um protocolo separado fixa a impressão digital do manifesto, as dependências, a revisão base local, QLoRA NF4 fresca (sem parente), r=4, alpha=8, q/v, dropout=0, 1 época, 84 linhas, lote 2, 42 passos AdamW a 5e-5, seed 261219. Inferência greedy, max_new_tokens=16, lote 4 e o mesmo percurso/parse determinístico para referência base e candidata.

A validação exige pelo menos duas novas respostas corretas em 28, sem perdas das anteriormente corretas. Só se ultrapassar esta porta se fixa a configuração e executa uma comparação emparelhada única do teste de 28 linhas, igualmente com mínimo +2 e zero regressões. Nunca promove automaticamente. Se não houver recursos suficientes para o lote fixo, espera; não muda parâmetros para obter um resultado.

O conjunto pré-registado não é integrado no gerador em execução nem na fila prática. O teste não entra no treino e não serve para escolher hiperparâmetros. O ensaio de modelo ainda não foi realizado. Uma cadeia legada incompleta e o pré-treino da base são limitações explícitas: a garantia é sobre esta experiência fresca e as exposições conhecidas, não sobre todo o histórico.

## Operação

Código e testes isolados, sem alterações de serviços, worker estável, pesos, permissões ou versões. As duas filas práticas mantêm 30 linhas cada, sem arquivo. O agendador local de dez minutos continua com resultado operacional 0 e IgnoreNew; seis novos ciclos foram adiados por lock ocupado, enquanto o worker independente produziu relatórios. Não se considera um adiamento aprendizagem; não se altera a prioridade interativa nem se cria uma segunda tarefa. NATS apresentou recuperação e rejeição de duplicado tardio em simulação. A dependência da sessão interativa mantém-se por resolver sem elevação de privilégios.

Próximo passo: preparar e executar o único ensaio fresco pré-registado sob admissão limitada ao lock XLD, respeitando pausas e o orçamento de recursos, começando pela validação. Só medir ganho do modelo quando houver inferência real comparável. Não publicar os ficheiros locais de dados, impressões digitais de relatórios nem configurações privadas.
