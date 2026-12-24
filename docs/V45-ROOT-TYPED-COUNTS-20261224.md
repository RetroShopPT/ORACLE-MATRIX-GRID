# NEO — tipos exatos dos contadores na linhagem V45

Hipótese única: a verificação de proveniência da raiz e dos antepassados
do adaptador ARM64 v45_translate aceitava contadores e IDs não inteiros
que comparam iguais a inteiros em Python. A integridade dos bytes por
SHA-256 não prova que o conteúdo obedece ao schema.

## Referência e alteração

Referência: PR #28, commit `06f29a31d88d9dd3b2d8078429ed97bfff5b2ba7`,
`labs/competency-v45-root/root_preflight.py`, blob
`725209ee14e06cfb1d961b848a92019e35b91feb`. Os quatro blobs desta
pasta foram conferidos pela impressão digital Git antes da experiência.

A igualdade Python permite `True == 1`, `False == 0` e
`80.0 == 80`; a igualdade das listas herda esse comportamento.
Exemplos adversários: `epochs: true`, `train: 80.0`,
`train_presentations: 80.0`, `train_shards: [true]` quando o shard
é 1, e `[false]` quando o shard é 0. Cada fixture tem um pin de
relatório correto e, quando se altera a raiz, a ligação ao pai é
recalculada. A alteração verifica o tipo inteiro exato em cada
contador, lista com um único elemento inteiro e igualdade do shard
com o identificador já validado. Um inteiro zero continua válido.
Não altera quaisquer gates ativos, formato de treino, pesos ou
política de seleção.

## Resultados

Linux x86_64 em ambiente independente, CPython 3.12.16; 21 fixtures
sintéticas: 17 inválidas e quatro válidas. A suite original passou
4/4 grupos, incluindo 17 casos de proveniência definidos previamente.
A nova regressão falhou 13 subcasos na referência, todos falsos aceites.
No candidato final, 5/5 grupos passaram (incluindo os 21 novos
subcasos). Resultado por fixture: 8/21 → 21/21 decisões corretas,
13 → 0 falsos aceites; os quatro controlos válidos preservaram a
resposta completa. Nenhuma escrita no percurso de preflight.

Três repetições, 2 100 pares por repetição, em ordem AB/BA, mesmos
ficheiros e pins, sem carregamento de modelo. Tempos em µs:

| Ensaio | Válidos P50 ref. → cand. | Válidos P95 | Inválidos P50 | Inválidos P95 |
|---|---:|---:|---:|---:|
| 1 | 724,191 → 651,368 | 2562,189 → 2550,346 | 543,707 → 338,630 | 2183,567 → 1398,028 |
| 2 | 543,081 → 554,836 | 3491,617 → 3431,680 | 599,076 → 354,127 | 2885,560 → 2348,712 |
| 3 | 579,843 → 576,631 | 2717,679 → 2383,820 | 565,613 → 346,861 | 3807,801 → 3089,072 |

Os inválidos podem terminar mais cedo (não interpretar como benefício
da inferência); a mediana dos válidos oscila. Não há demonstração de
ganho de latência total do Morpheus. Total 6 300 pares, sem divergências
nos resultados do candidato ao longo das repetições. A precisão
aqui é da classificação de proveniência sintética, não do modelo.
A aceitação de um manifesto bem tipado não prova independência
dos dados nem aprendizagem. O ensaio nativo foi adiado por falta
de lease; sem instalação no sistema ativo. A remediação V45 continua
pendente de raiz explícita e holdout independente.

## Reproduzir

```sh
python -B -m unittest -q
python -B benchmark_training_types.py --baseline /path/to/previous/root_preflight.py --repeats 100
```

Não incorporar estas fixtures em treino nem inferir aprendizagem
com base em resultados de ferramentas.
