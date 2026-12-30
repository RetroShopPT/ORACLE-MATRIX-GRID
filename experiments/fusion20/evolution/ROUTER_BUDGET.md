# MORPHEUS · Diagnóstico do motor com um prazo exterior curto

Quando o inventário B excede o prazo, o observador omite a consulta
dos modelos residentes B. Se o router também aguardar pelo inventário,
um leitor de cinco segundos pode desistir antes de chegar o diagnóstico
explícito do router, mesmo com HTTP 200.

A experiência transfere três segundos da consulta omitida para a leitura
do router apenas após TimeoutError no inventário B. A ordem é a de
router_observation.observe com early=False. Não há pedidos adicionais.
O orçamento nominal máximo continua em seis consultas de cinco segundos.
No ramo de transferência, cinco consultas somam no máximo 28 segundos.
O adaptador tem de limitar a duração total de cada operação, incluindo
leitura e descodificação. Um timeout de inatividade de socket não garante
esse limite. O laboratório não instala adaptadores nem muda o vigilante.

O segundo valor de diagnose indica apenas a resposta explícita
ollama_unavailable. Um resultado falso pode ser inconclusivo. Nem este
sinal nem a disponibilidade do inventário autorizam repetir inferências,
libertar reservas ou reiniciar serviços.

## Reprodução

Na pasta evolution executar python -B bench_router_budget.py e
python -B -m unittest test_router_budget. As 100 simulações emparelhadas
usam o mesmo relógio virtual, o mesmo conteúdo e atrasos do router
de 6000 a 7980 ms em passos de 20 ms. Foram escolhidas especificamente
para exercitar a fronteira entre os dois prazos.

| Métrica sintética | Referência | Candidata |
|---|---:|---:|
| Diagnósticos explícitos recuperados | 0/100 | 100/100 |
| Consultas | 500 | 500 |
| Duração média da observação | 10,003 s | 11,993 s |

O custo médio adicional neste conjunto foi de 1,990 s. O objetivo é
localizar uma falha. Não se mediu uma aceleração do chat. Há testes
para respostas saudáveis, recusas, falhas de outros sinais, igualdade
no limite, estados inesperados e isolamento entre execuções.
