# Avaliação emparelhada: correlação de resultados em transportes assíncronos

Experiência isolada, pai PR #49 (`fde83286445494cb553cb2600e25d57f14d82763`).
Não altera o runner, o contrato de tokens, o scorer, as políticas de acesso,
a estratégia de treino nem a produção.

## Hipótese e contraexemplo

O adaptador posicional documenta que não deteta a troca silenciosa de
respostas válidas de um lote. Se um produtor assíncrono devolver resultados
por ordem de conclusão, o emparelhamento por posição pode atribuir uma
resposta correta ao exercício errado. Uma regressão assim medida não é
uma regressão de pesos. Também é possível ocultar um erro por uma troca.

Proposta: um adaptador opt-in, com ticket opaco único por execução, lote e
posição, transportado desde a submissão pelo produtor até à resposta.
Valida cardinalidade, forma, pertença e unicidade antes de descodificar;
repõe ordem original e utiliza o mesmo scorer, diagnóstico e checks.
Não admite respostas de lotes anteriores, duplicados ou tickets estranhos.
Não devolve prompts, tickets, tokens individuais nem textos no relatório.
Um erro invalida a avaliação completa, sem retry. O produtor continua
responsável por anexar o ticket correto à resposta no momento da submissão,
não depois da recolha. O adaptador não autentica o produtor nem prova
correção de uma associação maliciosa ou errada com ticket válido.
Não há implementação de transporte real neste PR.

## Medição anterior à alteração

Python 3.12.16, Linux x86_64 independente, sem GRID, GPU ou modelos.
45/45 testes do pai aprovados. Controlo original de 96 literais distintos,
12 lotes de oito por braço, 32 repetições por modo (3072 ocorrências/arm,
não 3072 exercícios únicos). Nenhum exemplo integra treino, RAG, prática
ou o holdout V45. O gerador simulado produz a resposta correta, transporta
a identidade e, nos controlos, altera a ordem ou um ticket. A referência
ignora a identidade, como exige o contrato posicional existente.

| Controlo | Referência antes da alteração (cenários exatos/aceites) | Candidato (cenários exatos/aceites) |
|---|---:|---:|
| Ordem original | 32/32 | 32/32 |
| Inversão só no candidato | 0/32 | 32/32 |
| Permutação em ambos os braços | 0/32 | 32/32 |
| Ticket duplicado | 0/32 | 0/0 (32 rejeitados) |
| Ticket estranho | 32/32 | 0/0 (32 rejeitados) |

A inversão causava 3072/3072 respostas corretas da referência e 0/3072 no
candidato, apesar de ambas as simulações gerarem todas corretamente.
Com correlação, 3072/3072 em ambos. Na permutação, 336/3072 em cada braço
antes e 3072/3072 depois. Os 64 cenários de avaliação inválidos deixaram de produzir uma comparação.
Os controlos ordenados conservaram o relatório completo, incluindo
contagem de tokens, diagnóstico e métricas simuladas.

## Latência e regressões

No benchmark sem modelo (80 rondas por implementação, cinco aquecimentos,
ordem alternada, 96 casos por ronda, dois braços), P50/P95 de parede:
referência pré-alteração 1,753/4,112 ms; comparação simultânea
referência 1,540/2,912 ms, candidato 1,561/2,756 ms.
As métricas de geração do simulador são constantes, não latência de
Morpheus. Variação entre rondas/execuções; não se demonstra aceleração.
55/55 testes aprovados, incluindo identidade antiga de braço, lote e
execução, prompts duplicados, lote final parcial, tokens inválidos, erros
de tempo, interrupções e o limite do produtor que troca payloads mantendo
tickets válidos. Sem regressão observada no percurso sintético ordenado.

## Próximo passo e rollback

Confirmar em staging que o produtor real preserva a identidade até
à recolha, com o mesmo benchmark, leases e margem de recursos. Antes
de usar para decisões de modelos, testar o percurso real autorizado e
a hipótese EOS já registada, sem repetir o treino answer-only rejeitado.
Este resultado é fiabilidade de atribuição de testes, não ganho de
qualidade/latência do modelo, nem job GRID ou alteração operacional.
Rollback: não importar o novo módulo; os ficheiros do pai permanecem
byte a byte inalterados. Nenhuma instalação nem promoção automática.

Reprodução na pasta `labs/competency-v45-transfer`:
```sh
python -B -m unittest discover
python -B bench_keyed_pairs.py
```
