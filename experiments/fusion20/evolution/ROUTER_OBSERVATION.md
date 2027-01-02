# MORPHEUS · Deteção antecipada de uma ligação recusada

A consulta dos modelos disponíveis e residentes pode atrasar a observação
de uma falha no router. Este ensaio antecipa apenas a leitura de saúde
do router. Mantém a ordem interna dos dois inventários e a última leitura
do NEBU. A referência mede o primeiro instante em que o diagnóstico se
torna possível, mesmo que o consumidor habitual só publique no fim.

## Utilização no laboratório

Usar `observe(read, early=True, notify=sink)` com um adaptador de confiança.
Cada identificador corresponde a uma única consulta de leitura com prazo
e tamanho limitados. O adaptador devolve JSON descodificado e só propaga
`ConnectionRefusedError` para uma recusa explícita do destino direto.
Os erros de HTTP, tempo esgotado ou descodificação devem produzir
`OSError` sem esse subtipo ou `ValueError`. O destinatário local deve
ser rápido, sem bloqueio, repetição ou ações operacionais.

Uma resposta vazia válida, uma recusa e uma resposta desconhecida são
estados distintos. Só a recusa do router gera um aviso transitório.
A falha do destinatário fica registada no valor de retorno quando há
recusa. Os resultados podem mudar entre leituras. Antecipar o router
também envelhece essa observação no fim da sequência e atrasa o início
do inventário. Para qualquer decisão posterior é necessária nova
verificação independente, com as reservas e permissões existentes.
O ensaio não determina se há capacidade de inferência.

## Reprodução

Na pasta deste ficheiro, com Python 3.12, executar
`python -B -m unittest discover` e `python -B bench_router_observation.py`.
O segundo comando reproduz 100 sequências sintéticas com relógio virtual.
Cada par recebe as mesmas durações. Os percentis usam a posição inteira
arredondada para cima. Valores em milissegundos.

| Medida | P50 | P95 | P99 |
| --- | ---: | ---: | ---: |
| Recusa após os inventários | 3020 | 3920 | 4000 |
| Recusa antes dos inventários | 2000 | 2000 | 2000 |
| Sequência completa nas duas ordens | 3023 | 3923 | 4003 |

Os casos negativos incluem timeout, recusa noutro destino, dados
incompletos, falha do destinatário e cancelamento. O relógio virtual
isola o efeito da ordem. Os valores não estimam o tempo até ao primeiro
token ou a duração de uma conversa. Não existe integração automática.
Para regressar à referência, omitir `early` ou usar `early=False`.
