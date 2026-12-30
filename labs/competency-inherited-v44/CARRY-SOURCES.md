# NEO · Capacidade de avaliação de ADD.B por origem

A soma 256 tem 128 pares de bytes sem distinguir a ordem. Se 122 já
apareceram na linhagem conhecida, restam seis. Um par adicional num
banco reservado deixa apenas cinco. Repetir um par pela ordem inversa
mantém os seis. O mesmo limite de 128 aplica-se à soma 255. Esta regra
aplica-se apenas à pergunta sobre o bit C de ADD.B.

## Como interpretar o diagnóstico

A opção `additional_sources` de `diagnose_exposure` recebe um dicionário
com cinco listas ou tuplos de projeções revistas. As chaves são
`practice`, `earlier`, `regression`, `generated` e `legacy`. Uma origem
em falta dá erro. Uma lista vazia só representa uma origem verificada
como vazia. Cada linha sem projeção deve ser representada por `None`.
O campo `union.status` bloqueia a qualificação nesse caso, mesmo que o
limite teórico `hypothetical_capacity` pareça suficiente.

O diagnóstico agrega treino, validação e teste da linhagem conhecida
com as cinco origens externas. Cada par guarda um bit por origem.
`also_in_lineage` conta pares distintos da origem externa já presentes
na linhagem. `external_only` conta os restantes uma única vez entre
todas as origens. O relatório original permanece disponível sem alterações.

Uma colisão com um banco de avaliação não prova que o modelo tenha visto
esse exemplo no treino. O chamador ainda tem de demonstrar a origem,
a integridade e a completude das projeções e a raiz da linhagem.
Este diagnóstico nunca admite exercícios nem altera o currículo.

## Comparação de 30 de dezembro de 2026

Referência em `6e2267e05f5cd0242f6cda7f24c34bd777d235be`. Cinco gerações
sintéticas, raiz deliberadamente não confirmada, quota de seis por faixa.
Duas somas de fronteira vezes cinco origens. Dez cenários de escassez
e dez controlos, com repetições dos mesmos operandos por origem.

| Medida | Linhagem | Com origens externas |
|---|---:|---:|
| Insuficiências detetadas | 0/10 | 10/10 |
| Controlos de inversão corretos | 10/10 | 10/10 |
| P50 por chamada (ms) | 2,131 | 2,677 |
| P95 (ms) | 3,900 | 4,943 |
| P99 (ms) | 5,203 | 9,726 |

Python 3.12.16 em ambiente isolado fora do GRID. Para a soma 256 e
a origem generated, duas rondas de aquecimento seguidas de 100 pares
com ordem alternada, pelo mesmo percurso de diagnóstico. O custo adicional
é exclusivo da opção. P99 é sensível a ruído com esta amostra. Não houve
medição do MORPHEUS, validação dos bancos reais ou aprendizagem de pesos.

A bateria passou de 198 para 205 testes aprovados com as quatro referências
C compiladas. Uma enumeração independente por conjuntos verificou 65 536
pares ordenados e 32 896 pares distintos após normalização. Para reproduzir
os testes novos e a comparação a partir deste diretório, executar

```sh
python3 -B -m unittest test_carry_sources
python3 -B bench_carry_sources.py
```

Para voltar ao percurso anterior basta omitir a opção. Antes de usar
bancos reais, verificar os manifestos e os totais por origem e rejeitar
projeções incompletas.
