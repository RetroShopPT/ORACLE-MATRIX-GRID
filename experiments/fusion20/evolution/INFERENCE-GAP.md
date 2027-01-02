# NEBU · Diagnóstico de ciclos sem registo durante a proteção de inferência

Uma consulta de inventário pode ter sucesso enquanto o especialista
adia trabalho por inferência. O coordenador pode sair antes de gravar
um registo quando encontra a proteção ativa. Um código de saída zero
deixa em aberto se o trabalho foi feito.

## Como comparar

Em ambiente isolado, executar `python -B -m unittest discover` nesta pasta
ou selecionar `python -B -m unittest test_lease_health test_lease_resource_evidence test_lease_scope_timing test_inference_gap`
para reproduzir o conjunto de testes de diagnóstico.

A função `diagnose(window, before, after, *, budget_seconds, worker_max_age)`
recebe a janela fechada de [lease_health](LEASE-HEALTH.md) e duas
observações recolhidas de forma independente. Usar a hora UTC da mesma
máquina. O limite de idade do estado do especialista é um parâmetro do
diagnóstico. O orçamento deve corresponder ao percurso observado.
Nenhum destes valores autoriza recuperação.

| Entrada por observação | Significado |
| --- | --- |
| `at` | Instante da recolha em segundos Unix |
| `marker_sha`, `marker_started`, `stable` | SHA-256 local, início Unix e verificação de estabilidade antes e depois de recolher os sinais. Na ausência do marcador usar dois valores nulos e indicar a estabilidade. |
| `worker`, `reason`, `observed_at` | Estado, motivo e instante ISO 8601 UTC do especialista |
| `last_slot`, `last_cycle` | Último intervalo gravado e instante Unix do respetivo registo |
| `inventory`, `scope`, `health_http` | Estado do inventário, âmbito e código HTTP |
| `residents`, `secondary` | Contagens dos dois motores na amostra. Usar nulo se a leitura falhar. |

É necessário verificar a ausência dos ficheiros no intervalo completo.
Uma falha de leitura deve ser indicada como `unreadable`. A função mantém
o resumo anterior integralmente em `slots` e conta em separado a sequência
final sem ficheiros. Uma observação ilegível interrompe essa sequência.
O diagnóstico exige que o marcador já excedesse o orçamento na primeira
leitura, que as duas leituras confiram e que a segunda contenha um
adiamento novo, posterior à primeira leitura. A última execução registada
tem de coincidir com a fronteira observada nas duas amostras.

## Resultado de 29 de dezembro de 2026

No mesmo intervalo de 12 períodos fechados, a referência e a candidata
contaram cinco adiamentos por reserva e sete períodos desconhecidos.
A candidata localizou os sete no fim da janela e identificou um marcador
persistente com adiamentos por inferência. Nas duas amostras separadas
por 110 segundos, o inventário respondeu com sucesso e os dois motores
indicaram zero modelos residentes. A idade observada do marcador chegou
a 2 222 segundos. As amostras foram recolhidas no destino e a comparação
correu em Linux isolado.

Os 28 testes anteriores e dez testes adicionais passaram. Em 64
combinações sintéticas, as quatro com todos os sinais necessários foram
detetadas e as outras 60 ficaram inconclusivas. Inventário e residência
são contexto, sem influência na classificação principal.

## Limites e recuperação

O resultado identifica uma associação. Não comprova inatividade do
motor, interrupção de um pedido, identidade do detentor da reserva ou
disponibilidade para inferência. Uma exceção durante a execução ou uma
falha ao confirmar o estado de repouso podem deixar a mesma evidência.
Preservar a proteção até revisão autorizada, verificar pedidos pendentes
e estado dos motores, e exigir confirmação de retoma por um ciclo novo
e um resultado útil. Não há ações sobre processos, reservas ou ficheiros.
Não se mediu tempo de resposta do chat nem aprendizagem do modelo.

## Continuidade entre janelas de uma hora

Quando todos os períodos da janela estão ausentes, a última execução
já saiu da janela. Sem evidência adicional, o resultado continua
inconclusivo. Para investigar esse caso, usar a opção de leitura seguinte.

```python
result = diagnose(window, before, after, history=prefix,
                  budget_seconds=280, worker_max_age=120)
```

O prefixo tem a mesma estrutura da janela. Começa exatamente no último
ciclo observado e termina no início da janela, com o fim exclusivo.
As duas partes juntas admitem no máximo 2 016 períodos de cinco minutos.
O prefixo não substitui registos locais. Uma janela com um registo,
um intervalo sobreposto ou uma descontinuidade entre janelas provoca
`ValueError`. Recolher de novo e usar o percurso normal se já houver
um ciclo na janela atual.

Para cada período após o último ciclo é obrigatória uma entrada explícita
`{"slot": n, "missing": true}`. Na recolha, confirmar a ausência com
`lstat()` no diretório validado. Tratar ligações quebradas, erros de
permissão e leituras incompletas como indeterminados. Interromper em
caso de mudança de diretório ou de origem. Ver a
[documentação de pathlib](https://docs.python.org/3/library/pathlib.html#pathlib.Path.stat).
Não inventar entradas para completar uma série parcial.

A comparação isolada de 29/12/2026 usou o mesmo par de amostras e
os mesmos 12 períodos fechados. A referência ficou inconclusiva.
Com a última execução e mais seis ausências verificadas no prefixo,
o diagnóstico identificou 18 ausências consecutivas no total
(`absent_since_last_cycle`). Os 12 períodos da janela mantiveram-se
desconhecidos e o resumo horário permaneceu idêntico. O histórico
não demonstra que houve 18 tentativas nem que o marcador esteve ativo
sem interrupção.

Executar também `python -B -m unittest test_inference_history`.
Os testes comparam o resultado com a janela completa e retiram uma
observação de cada vez para verificar a recusa de evidência incompleta.
A omissão de `history` mantém o percurso anterior. Não há alterações
ao mecanismo de retoma ou ao estado dos serviços.
