# NEBU · Localizar a fase de uma falha de inferência

## Porque é necessário

Uma proteção persistente e um inventário disponível não indicam em que
fase terminou o pedido anterior. Até uma recusa antes da execução e uma
recusa após a resposta podem ter a mesma mensagem. Os registos históricos
continuam insuficientes para atribuir a causa inicial.

O adaptador experimental envolve uma chamada síncrona ao mecanismo de
admissão existente. Em ambiente isolado, com funções sintéticas, usar
`observe(infer, root, execute, ready, idle, sink=events.append, **options)`.
O chamador mantém as decisões de admissão e recuperação. O observador
não abre ficheiros nem obtém reservas.

Quando uma exceção chega ao observador, este comunica uma única vez a
última fase observada, a categoria do erro, a contagem de verificações
de repouso e o tempo decorrido em milissegundos. A medição inclui a espera
pela admissão. A recolha exclui texto livre, argumentos, respostas e
identificadores. O destino deve ser local, de confiança e não bloqueante.
Uma falha normal do destino não substitui a exceção original.

| Fase | Última evidência observável |
| --- | --- |
| before_execute | O mecanismo ainda não chamou a execução |
| execute | A execução começou e não devolveu um resultado |
| after_execute | A execução devolveu um resultado sem verificação posterior de repouso |
| idle_check | Uma verificação de repouso começou e lançou uma exceção |
| idle_unconfirmed | A última verificação devolveu falso |
| idle_unknown | A última verificação devolveu um valor não booleano |
| after_idle | A última verificação devolveu verdadeiro antes da falha |

A fase não identifica por si só a causa. Um erro de consulta absorvido
pelo verificador que devolva falso continua indistinguível de um motor
ocupado. Uma terminação abrupta pode impedir qualquer registo. Um HTTP
503 só é identificado se a exceção correspondente chegar ao observador.
Consultar a [hierarquia de erros de urllib](https://docs.python.org/3/library/urllib.error.html).

## Comparação de 29/12/2026

Executar nesta pasta `python -B -m unittest test_inference_phase` e
`python -B bench_inference_phase.py`. O ensaio compara o mesmo simulador
com e sem observador. Os dois percursos propagaram as mesmas exceções e
mantiveram a sequência de chamadas. Em dois grupos de três falhas, a
classe e mensagem eram iguais dentro de cada grupo. As fases distinguiram
as seis situações. A cobertura de registos estruturados corretos passou
de 0/12 a 12/12. Esta métrica mede instrumentação.

Medição em Linux isolado, Python 3.12.16, em microssegundos por chamada.
Cada percentil é calculado sobre 50 médias de lotes de 200 chamadas
com ordem alternada, após dois lotes de aquecimento. Inclui a preparação
dos casos e o registo em memória.

| Percurso sintético | P50 anterior | P50 com registo | P95 anterior | P95 com registo |
| --- | ---: | ---: | ---: | ---: |
| Sucesso | 7,188 | 8,257 | 10,633 | 13,893 |
| Repouso sem confirmação | 11,790 | 16,481 | 24,499 | 33,318 |

Há custo adicional nos dois percursos. Não se mediu a latência do chat
ou a qualidade de um modelo. Não existe ativação automática. A reversão
consiste em voltar à chamada direta. Antes de qualquer integração,
repetir com uma cópia isolada do mecanismo nativo e funções simuladas.
Não inferir autorização de retoma a partir deste registo.
