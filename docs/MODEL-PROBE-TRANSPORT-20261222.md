# Avaliador local — interrupção segura perante falha de transporte (22/12/2026)

Hipótese: uma resposta HTTP sem marcador terminal ou um timeout não é uma
resposta errada do modelo; além disso, a execução remota pode continuar.
O avaliador anterior contabilizava o caso como `api_error` ou `incomplete`
e avançava para os restantes casos. Isto é especialmente relevante após
um timeout de inferência; não demonstra a causa do timeout do Llama.

A alteração experimental aborta imediatamente com `ProbeInterrupted`,
sem guardar o caso incerto nem enviar novo pedido. O prefixo já confirmado
permanece persistido. O chamador deve possuir o lease existente e confirmar
backend idle/recuperação antes de uma nova sessão; a alteração não apaga
marcadores, não repete automaticamente pedidos e não altera scheduler,
modelos ou routing. Uma resposta terminal com limite de tokens continua
legitimamente incompleta. Mensagens de erro do motor não são guardadas.

## Comparação controlada
Mesmo mock e mesmos 24 casos sintéticos de teste (distintos do holdout
privado), injetando falha no quarto pedido:

| Cenário | Referência: pedidos / linhas persistidas | Candidato: pedidos / linhas persistidas |
|---|---:|---:|
| Timeout | 24 / 24 | 4 / 3 |
| Stream Ollama truncado sem terminal | 24 / 24 | 4 / 3 |

A referência comunicava 23/24 apesar de a quarta resposta não estar
confirmada. O candidato não produz um score final falso; a retoma simulada,
após nova sessão de guard/recovery, perfaz 25 pedidos e 24 resultados únicos
(uma eventual repetição do caso incerto). As latências de múltiplas sessões
continuam não comparáveis. O protocolo de checkpoint passa de 1 para 2:
não reinterpretar checkpoints antigos, preservá-los sem sobrescrever para
auditoria, pois não demonstram terminal de transporte para todos os casos.
Não há alteração de versão de produção.

## Testes
15 grupos de asserções do probe + 8 do comparador + 17 unittest (9 existentes
e 8 novos), aprovados no ambiente independente e Linux com locks existentes,
worker idle e CUPS ativo. Windows: staging verificado por hash, execução
adiada porque não foi possível adquirir o lease; não intervir no worker.
Mac: sem ensaio neste ciclo por carga. Teste Linux direto, não despachado pelo
GRID. Nenhuma inferência ou treino real nesta validação.

Os casos incluem timeout sem checkpoint, stream SSE sem [DONE] apesar do
finish stop, JSON inválido, erro explícito, terminal length, retoma com
prefixo e recusa de checkpoint antigo. Não é melhoria de velocidade nem de
precisão do modelo, mas elimina 20 pedidos subsequentes durante a falha
simulada e evita atribuição indevida ao modelo. Próxima etapa: ensaio
guardado e comparável Qwen/Llama no mesmo motor e holdout, somente com
capacidade e lease, mantendo o conjunto de avaliação fora do treino.
