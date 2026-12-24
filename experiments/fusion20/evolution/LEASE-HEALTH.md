# MATRIX GRID — diagnóstico temporal de adiamentos de lease

Diagnóstico offline para a supervisão já existente; não instala tarefas, não
abre ou retira locks, não altera a cadência, as filas, o treino ou os modelos.
Lê apenas um snapshot de metadados de slots UTC fechados, explicitamente
fornecido pelo operador, sem prompts, respostas ou artefactos de modelos.

## Problema e contrato

A contagem por estado não conserva a sequência temporal. Seis adiamentos
seguidos e seis separados por verificações podem ter contagens idênticas,
mas são situações distintas. O estado Ready e o código de saída zero de
uma tarefa também não provam que o trabalho delegado tenha obtido o lease.

`lease_health.py` sumariza o intervalo [start,end), máximo 2016 slots de
300 segundos (sete dias), contando oportunidades observadas, sequência
máxima e sequência no fim do intervalo, e a última verificação de prática
reportada com presença de auditoria. As lacunas, leituras indisponíveis e
registos contraditórios interrompem a sequência; não são imputados como
adiamentos ou sucessos. Uma auditoria presente não atesta o seu conteúdo.
O resumo não prova ocupação contínua, a identidade do proprietário do lock,
aprendizagem de pesos ou execução de um teste independente. Não tem
limiar de alerta nem ações sobre o coordenador.

Exemplo sintético (o slot 100 começa no segundo 30000):

```json
{"start":100,"end":102,"records":[
  {"slot":100,"record_slot":100,"observed_at":30001,"interval_seconds":300,
   "status":"practice_checked","reason":null,"audit_present":true,
   "training":false,"promoted":false},
  {"slot":101,"record_slot":101,"observed_at":30301,"interval_seconds":300,
   "status":"deferred","reason":"lock_unavailable","audit_present":false,
   "training":false,"promoted":false}
]}
```

```sh
python -B lease_health.py snapshot.json
python -B -m unittest -q test_lease_health
python -B bench_lease_health.py
```

A entrada UTF-8 está limitada a 2 MiB, rejeita duplicados de campos JSON,
constantes não JSON, intervalos inválidos e slots duplicados ou fora do
intervalo. Nenhum dado real faz parte dos fixtures.

## Medição e regressões

Referência: projeção de contagens por estado usada no histórico horário, não
um classificador ativo. Em 4096 sequências binárias sintéticas de 12 slots,
com o critério **apenas de teste** de seis adiamentos consecutivos no fim,
a referência por contagem total produz 2446 falsos positivos e zero falsos
negativos; o diagnóstico temporal produz zero divergências contra a expressão
regular independente (64 positivos). 16384 sequências de sete slots e quatro
estados verificam a sequência máxima, cauda e última prática. Oito grupos
novos aprovados.

Em CPython 3.12.16 isolado, 23 grupos anteriores passaram em ambas as
árvores. Um grupo existente, test_evolution.Test.test_pairs, ficou bloqueado
em ambas por translate45 não disponível neste ambiente; não foi substituído
por um stub. Nenhuma regressão observada nos grupos executáveis.

20 lotes de 500 janelas sintéticas de 72 slots: projeção simples P50/P95
6,762/11,754 µs, diagnóstico completo 86,305/104,252 µs. O custo adicional
é esperado pela validação e classificação; não há melhoria de latência
demonstrada, nem medição de inferência ou despacho GRID. Esta ferramenta
permanece experimental, destinada à supervisão offline, sem deployment.

A referência não é substituída nem alterada. O próximo passo, caso a
contenção observada se torne persistente, é investigar separadamente os
limites e proprietários efetivos e ensaiar uma oportunidade de avaliação
limitada em staging; qualquer alteração à política de trabalho requer
aprovação explícita. Nunca remover um lock ou forçar a interrupção de treino.
