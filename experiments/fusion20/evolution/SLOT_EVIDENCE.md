# NEBU e NEO · Evidência por intervalo de cinco minutos

O resumo de reservas continua a descrever apenas o coordenador. Um ciclo
com `training=false` pode coincidir com treino do especialista. Um erro de
tempo limite no laboratório NATS também pode coincidir com esse treino.
A coincidência temporal não demonstra causa, duração ou conclusão de um
trabalho distribuído.

## Contrato de leitura

`slot_evidence.reconcile` recebe o intervalo fechado para auditoria
`[start, end)` em índices de cinco minutos e as linhas de `lease_health`.
As três listas adicionais são projeções de metadados já recolhidos e validados
pelo chamador. Usar segundos Unix inteiros de observação, com origem em
[instantes com fuso explícito](https://docs.python.org/3.12/library/datetime.html#datetime.datetime.timestamp).

- Em `reports`, usar apenas relatórios completos com `report_id` inteiro
  positivo estável na janela, `observed_at` e `optimizer_updates` positivo.
  Uma réplica conserva a identidade. Versões divergentes invalidam o ensaio.
- Em `nats`, cada `slot` tem um único `status` igual a `pass` ou `failed`.
  Só a falha tem `error` normalizado para `TimeoutError` ou `other`.
- Em `deferrals`, indicar `observed_at` e `status` igual a `resource_deferred`.
  Várias amostras no mesmo intervalo contam uma vez.

A saída preserva o resumo do coordenador e acrescenta os totais observados.
`missing_slots` refere-se ao laboratório NATS. `reports_without_cycle` conta
relatórios sem linha do coordenador com o mesmo índice. Registar a cobertura
de cada origem separadamente. Uma lista vazia só indica ausência de evidência
fornecida. Um adiamento e um relatório podem pertencer ao mesmo intervalo.
Nunca inferir disponibilidade de recursos ou aprendizagem a partir destes totais.

## Reprodução em isolamento

Nesta pasta, executar `python -B -m unittest discover` e
`python -B bench_slot_evidence.py`. A referência de desempenho é uma
pesquisa sequencial independente sobre as mesmas entradas válidas, criada
para este ensaio. A versão anterior do resumo não fazia esta junção.

Com Python 3.12.16, passaram os 103 testes de referência e os 110 da
candidata. Em 288 intervalos sintéticos, os dois métodos obtiveram os
mesmos resultados, incluindo 432 relatórios, 62 intervalos com erro de
tempo limite e 144 com adiamento e relatório. Após cinco pares de aquecimento,
50 pares alternados deram as seguintes latências por janela em memória.

| Método | P50 | P95 |
|---|---:|---:|
| Pesquisa sequencial | 14,142 ms | 18,284 ms |
| Junção por índice | 0,764 ms | 1,637 ms |

Sem leitura de disco na medição, inferência ou alteração do coordenador.
Para reverter basta deixar de usar o módulo experimental. Os testes usam
apenas exemplos sintéticos e não constituem material de treino.
