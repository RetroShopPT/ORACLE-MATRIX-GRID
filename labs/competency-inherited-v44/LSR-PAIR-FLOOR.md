# NEO · Pares de LSR.W #1 com duas respostas corretas

Na avaliação de LSR.W #1, somar os acertos pode ocultar pares em que ambas as respostas têm de estar corretas. Com a ordem fixa, subtrair aos acertos o máximo de pares distintos cobertos por emparelhamento dá o mínimo garantido para uma série de contagens por bloco. Em 243 cenários sintéticos o cálculo acertou em 243 mínimos, contra 155 com o total global. Dois limites inferiores não demonstram uma melhoria do modelo.

## Exemplo

Com dois blocos de dois operandos, na ordem 0, 1, 2, 3, dois acertos
no primeiro bloco e nenhum no segundo garantem um par completo.
Um acerto por bloco permite zero pares completos. Se a ordem passar
a 0, 2, 1, 3, os mesmos dois acertos no primeiro bloco garantem zero.
As duas perguntas de cada par diferem no bit menos significativo.

## Cálculo

Cada acerto de um bloco é um vértice à esquerda. Liga-se aos pares que
têm pelo menos um membro nesse bloco. Um emparelhamento máximo atribui
um acerto por par distinto. Todas as vagas restantes só podem incidir em
pares já cobertos, caso contrário haveria um aumento do emparelhamento.
É sempre possível preenchê-las com posições livres do respetivo bloco.
Cada par contém duas posições. Assim, cada acerto adicional completa
exatamente um par. O limite é atingível para essa série de contagens
isolada. Interações entre métricas podem restringir ainda mais as soluções.

## Validação

Nesta pasta, executar `python -B bench_lsr_pair_floor.py` e
`python -B -m unittest discover`. Foram enumeradas as 256 máscaras de
acerto por ordem em três ordens sintéticas. Cada ordem produz 81 vetores
de contagens. O limite agregado max(0, acertos menos número de pares)
subestimou o mínimo em 88 casos. Nenhum método o sobrestimou.
O ensaio opcional `python -B check_lsr_pair_floor.py` usa o
[fluxo máximo do SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csgraph.maximum_flow.html)
para conferir 100 ordens adicionais de 600 operandos sintéticos.

## Limites e reversão

Invocar `paired_floor` com os mesmos argumentos de `lsr_receipts.verify`,
a ordem congelada e hashes de origem verificada. O leitor valida o prefixo
e devolve None enquanto faltarem blocos. As quatro saídas são mínimos
individuais. Não se pode inferir quais os pares, a primeira divergência,
a diferença real entre modelos ou transferência para outra família.
O diagnóstico não altera critérios de admissão, treino, relógio, pesos,
recibos ou avaliação. Basta retirar a chamada para voltar ao leitor anterior.
