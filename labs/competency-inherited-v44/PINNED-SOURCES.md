# NEO · Integridade das projeções externas de ADD.B

Um banco pode perder um exercício e manter o mesmo número de linhas
se outra linha for repetida. No limite de seis pares disponíveis por
faixa, a omissão pode fazer parecer que há espaço para avaliar seis
casos quando só existem cinco.

## Utilização em ensaio

`diagnose_pinned_exposure` recebe os argumentos de `diagnose_exposure`
e exige `additional_sources` e `expected`. O segundo é um manifesto
local independente com as mesmas cinco origens de [CARRY-SOURCES.md](CARRY-SOURCES.md).
Para cada origem guarda o total de linhas e o SHA-256 em hexadecimal
minúsculo. A entrada do resumo é a representação ASCII de
`json.dumps([name, rows], ensure_ascii=True, separators=(",", ":"))`.
Cada linha é uma projeção em tuplo de inteiros e cadeias de caracteres.
A ordem das linhas, a multiplicidade e a orientação dos operandos são
preservadas antes da normalização.

Fixar o manifesto durante a revisão independente, antes do transporte
ou da leitura para avaliação. Confirmar também a identidade dos ficheiros
de origem, a versão do projetor e a cobertura de todas as linhas.
Recalcular o manifesto a partir do material a testar anularia a proteção.
Guardar localmente os resumos, mesmo de conjuntos pequenos.

O diagnóstico rejeita origens ausentes, contagens ou resumos divergentes,
projeções desconhecidas e chaves mutáveis. Uma origem vazia requer
confirmação explícita no manifesto. O cálculo usa a mesma cópia imutável
que foi verificada. Uma falha deve interromper o ensaio, sem passar
automaticamente ao diagnóstico anterior.

O indicador `external_projection_pins_matched` confirma apenas a igualdade
com o manifesto fornecido. Duas linhas originais distintas podem ter a
mesma projeção. A proveniência continua por validar e a avaliação continua
bloqueada. O percurso original permanece disponível para exploração.
Para reverter o ensaio basta retirar a chamada opcional.

## Ensaio de 30 de dezembro de 2026

Referência em `5b02ce987a4ab4b9ad26aef54c31f55a8744c392`. Cinco gerações
sintéticas com raiz por confirmar. Duas somas de fronteira, 255 e 256,
vezes cinco origens. Em cada combinação, duas linhas válidas numa origem
e quatro origens vazias. Cinco alterações por combinação, com o mesmo
manifesto inicial. Remoção total, truncagem, repetição, substituição
e inversão de operandos. Esta última conserva a capacidade matemática,
mas altera os dados fixados. São cenários de teste e reutilizam operandos.

| Medida | Referência | Com manifesto |
|---|---:|---:|
| Alterações rejeitadas | 0/50 | 50/50 |
| Capacidade suficiente indicada incorretamente | 40/50 | 0/50 |
| Controlos intactos corretos | 10/10 | 10/10 |
| P50 por chamada (ms) | 2,675 | 2,798 |
| P95 (ms) | 3,402 | 4,075 |
| P99 (ms) | 3,848 | 4,513 |

O diagnóstico anterior confiava nas projeções entregues pelo chamador.
Nenhum dos percursos admitiu dados para treino ou avaliação. Medição
no controlo intacto de soma 255 e origem de prática, duas rondas de
aquecimento e 100 pares com ordem alternada. Os tempos incluem a
verificação do manifesto na variante e excluem a preparação do mesmo.
A verificação acrescentou custo. Não extrapolar para bancos completos
ou para a latência do MORPHEUS.

Python 3.12.16 em ambiente isolado fora do GRID, com quatro referências C
compiladas. Passaram os 205 testes anteriores e nove novos. Para reproduzir
a comparação e os testes específicos neste diretório, executar

```sh
python3 -B -m unittest test_pinned_sources
python3 -B bench_pinned_sources.py
```

Antes do ensaio com dados reais, reconciliar o número de linhas dos
ficheiros de origem com as projeções por categoria, incluindo as
desconhecidas. Não houve treino ou medição do modelo.
