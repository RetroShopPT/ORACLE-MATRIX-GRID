# Localizar o primeiro desvio de prazo

O último marcador pode identificar onde o cancelamento se tornou visível.
Uma gravação síncrona anterior pode ter consumido o prazo e a limpeza
pode prolongar a medição. Totais agregados por etapa perdem a ordem de
visitas repetidas. Preservar os relatórios históricos sem reatribuir causas.

O diagnóstico experimental mede um orçamento nominal desde a entrada
na operação. A diferença entre o início do temporizador externo e o
início da operação fica fora da medição. Uma fronteira coincide com o
fim da etapa que a atingiu. A resolução da comparação é de nanossegundos,
com apresentação em milissegundos truncados. Um excesso inferior a um
milissegundo pode surgir como zero. Usar budget_stage para distinguir
esse caso da ausência de desvio.

```python
async def work():
    trace = DeadlineTrace(30_000)
    try:
        trace.enter("commit")
        save()
        trace.enter("ack")
        await confirm()
    finally:
        evidence = trace.finish()
        await cleanup()
```

O chamador conserva o prazo, o tratamento de erros e o cancelamento.
No código real, guardar a evidência em memória acessível ao observador
e garantir a limpeza mesmo se a instrumentação falhar. O resultado
indica coincidência temporal. Não determina o motivo de uma falha,
a origem do cancelamento ou a duração de um pedido de inferência.

## Ensaio isolado de 30 de dezembro de 2026

Executar nesta pasta com Python 3.12 e a biblioteca padrão.

```
python -B -m unittest discover
python -B bench_deadline_trace.py
```

Quarenta sequências com relógio controlado, incluindo passagem de etapa,
visita repetida, limpeza lenta e conclusão dentro do prazo. A heurística
que atribui o excesso à última etapa observada acertou em 20/40 e a nova
medição em 40/40. A heurística é uma referência construída para o ensaio.
O observador anterior não declarava causalidade. A suite passou de 84
para 91 testes, todos aprovados. Inclui expiração real por asyncio e
cancelamento externo. Em 100 rondas alternadas após 10 de aquecimento,
a mediana por lote passou de 65,0 para 113,2 microssegundos e o P95 de
431,2 para 381,3 microssegundos. O P95 variou entre execuções.
Sem conclusão de aceleração ou melhoria de modelo. Sem acesso à rede,
ao broker ou a bases reais. A integração fica pendente.

Referências [asyncio.wait_for](https://docs.python.org/3.12/library/asyncio-task.html#asyncio.wait_for)
e [operações bloqueantes](https://docs.python.org/3.12/library/asyncio-dev.html#running-blocking-code).
