# Morpheus e NEBU · diagnóstico de indisponibilidade

Em laboratório, a referência `31646d3` já identificava o adiamento repetido perante uma reserva persistente. O mesmo resultado podia acompanhar tanto uma sondagem lenta como a ausência do processo indicado na reserva e recusas explícitas de ligação.

O novo `router_gap.review` preserva o diagnóstico e acrescenta um sinal para revisão humana. Recebe apenas metadados já recolhidos no mesmo computador. Exige dois inventários de processos completos, a mesma reserva e PID, duas recusas explícitas, avanço do estado do especialista e histórico consecutivo do watchdog. O último estado disponível do router precede pelo menos duas observações de indisponibilidade, com NEBU disponível e a quarentena presente. Estes estados são amostras pontuais. Uma leitura sem permissões, uma expiração de tempo, uma lacuna ou uma recuperação intermédia impedem a confirmação. O chamador deve incluir a sequência completa de observações a partir do último estado disponível.

O intervalo de transição é aberto à esquerda e fechado à direita. Uma coincidência com o fim de um prazo configurado não identifica o motivo da paragem. A [documentação do agendador](https://learn.microsoft.com/en-us/windows/win32/taskschd/tasksettings-executiontimelimit) descreve o limite. Os [códigos de estado](https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-error-and-success-constants) devem ser interpretados em conjunto com os eventos da tarefa. Não se deduz propriedade do processo, ausência de pedidos, libertação da reserva ou autorização para recuperar o serviço.

## Reprodução

Na pasta deste ficheiro, com Python 3.12, executar os dois comandos.

```sh
python3 -B -m unittest discover
python3 -B bench_router_gap.py
```

O ensaio cruza oito condições binárias sintéticas. A assinatura específica passou de 0/1 para 1/1. Os 255 controlos continuaram sem alarmes. Estes casos exercitam a regra e não estimam a taxa de acerto em incidentes reais. A bateria passou de 78 para 87 testes aprovados. Inclui variações de comprimento, relógio, estado do processo e recuperação.

Em Python 3.12.16, após dez lotes de aquecimento, 100 pares com ordem alternada e 100 chamadas por lote deram os seguintes percentis das médias por lote.

| Diagnóstico | P50 em µs | P95 em µs | P99 em µs |
|---|---:|---:|---:|
| Referência | 16,340 | 39,798 | 51,822 |
| Com revisão | 20,657 | 52,803 | 90,623 |

A revisão acrescentou custo no ensaio. Não se mediu geração, treino ou tempo de resposta ao utilizador. Os dados são sintéticos e reservados a testes. O módulo não inicia processos, não altera reservas e não foi ligado à produção. Para voltar à referência basta usar a função anterior. O próximo teste deve distinguir nova instância, reutilização de PID e recuperação confirmada por uma resposta completa.
