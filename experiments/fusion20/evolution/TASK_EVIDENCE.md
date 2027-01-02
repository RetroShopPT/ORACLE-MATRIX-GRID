# MORPHEUS · evidência de paragem de uma tarefa

O diagnóstico anterior verifica se o limite nominal cai na janela entre
a última resposta válida e a primeira indisponibilidade observada.
Uma coincidência temporal não identifica quem parou a tarefa nem explica
uma reserva anterior à indisponibilidade.

A [documentação da Microsoft sobre ExecutionTimeLimit](https://learn.microsoft.com/en-us/windows/win32/api/taskschd/nf-taskschd-itasksettings-get_executiontimelimit)
indica que o arranque a pedido ignora esse limite. O resultado
[0x41306](https://learn.microsoft.com/en-us/windows/win32/taskschd/task-scheduler-error-and-success-constants)
identifica uma execução terminada pelo utilizador segundo a tabela do
Programador de Tarefas. Não identifica uma pessoa, um evento de expiração
ou a causa da indisponibilidade do serviço.

## Contrato de leitura

`task_evidence.review_task` preserva o relatório de `router_gap.review`.
Só acrescenta indícios quando o diagnóstico anterior confirma a janela,
o processo ausente, a recusa da ligação e os adiamentos. Não executa
ações, não altera reservas e nunca confirma a causa da falha do router.

Um leitor de confiança deve fornecer os eventos relevantes completos do
canal operacional Microsoft-Windows-TaskScheduler para a mesma máquina,
tarefa e execução, pela ordem dos registos. Passar `None` se a origem ou
a cobertura não puderem ser verificadas. Não inferir o modo de arranque
pela configuração atual. Não enviar XML, nomes de contas ou mensagens.
Cada elemento tem apenas `code` inteiro, `at` em segundos UTC e `instance`
em formato UUID minúsculo sem chavetas. O leitor deve conferir o nome
da tarefa antes de o descartar. A função não autentica a recolha.

| Evento | Campo da instância | Evidência |
|---|---|---|
| 100 | InstanceId | Início da execução |
| 110, 119 | InstanceId | Arranque a pedido ou por início de sessão |
| 111 | InstanceId | Fim sem motivo específico |
| 202 | TaskInstanceId | Falha da ação. Não prova falha interna do processo |
| 329, 330 | TaskInstanceId | Paragem por limite ou a pedido |
| 331 | TaskInstanceId | Falha na configuração do temporizador |

Campos conferidos com os metadados do fornecedor de eventos do Windows.
O evento 332 refere-se a um arranque impedido por ausência de sessão.
Não demonstra que uma execução em curso terminou. Uma sessão terminada
exige prova independente. Identificadores discordantes, eventos repetidos,
tempos inválidos ou motivos incompatíveis produzem abstenção.

Para este ensaio conservador, o evento 100 tem de coincidir com o segundo
UTC comunicado para o início. Aceita-se um evento de lançamento até dois
segundos antes desse segundo e nunca depois do evento 100. A expiração
tem de caber na janela observada, respeitando a fração de segundo real.
Estas tolerâncias são experimentais. Podem excluir registos legítimos.

## Comparação sintética

A referência usa `router_gap.review` da revisão
`609a1b0bbc257a515111fd285999adf68c26a2ef`. Campos ausentes contam como
desconhecidos. Todos os casos têm a mesma coincidência temporal.
O critério é identificar os indícios do registo ou abster-se quando a
entrada é insuficiente. Não mede precisão de atribuição de causa real.

| Medida | Referência | Variante |
|---|---:|---:|
| Indícios identificados | 0/9 | 9/9 |
| Abstenções corretas | 13/13 | 13/13 |
| Causas declaradas ou permissões concedidas | 0 | 0 |
| P50 por lote de 22 casos | 0,681 ms | 0,946 ms |
| P95 | 2,268 ms | 2,266 ms |
| P99 | 2,897 ms | 2,801 ms |

Python 3.12.16 em isolamento. Quatro pares de aquecimento e 200 pares
alternados, com preparação de cada cenário em memória. A mediana subiu.
Não inferir melhoria na latência de resposta. A seleção de 33 módulos
Python de diagnóstico passou de 110 para 118 testes com os novos ficheiros.

Executar `python3 -B -m unittest test_router_gap test_task_evidence`
e `python3 -B bench_task_evidence.py` nesta pasta. Para reverter, manter
a chamada anterior. O ensaio não recolhe eventos, não ativa registos, não
reconfigura tarefas e não inclui dados de produção.
