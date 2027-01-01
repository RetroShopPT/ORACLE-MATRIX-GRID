# NEO · Pares de LSR.W #1 com uma ponta conhecida

Em LSR.W #1, se todas as linhas de um bloco tiverem o mesmo estado de acerto conjunto, a outra ponta do par conhece esse estado. Nos pares entre um bloco uniforme e um misto, atribuir ambas as contribuições ao bloco misto preserva o total e impede reutilizar uma linha para vários parceiros fixos. Em 30 000 resumos sintéticos, os intervalos com ambos os extremos exatos passaram de 29 476 para 29 532.

## Onde divergiam os métodos

Com a ordem `0,2 | 1,4 | 3,6 | 5,7`, emparelhar cada operando com o
seu vizinho que só difere no bit zero. Os dois primeiros blocos têm apenas
regressões. O terceiro tem um ganho e uma regressão. O quarto tem um
ganho e um acerto comum. O método anterior admite perder três pares.
Só são possíveis perdas de um ou dois pares. A resposta em 3 ou 6 que
é uma regressão pode ocupar apenas uma dessas duas posições.

## Porque se conserva a variação

Cada par soma duas vezes a diferença entre os indicadores de acerto
completo do candidato e da referência. Um bloco uniforme tem um único
estado entre os quatro possíveis. Numa ligação a um bloco misto, esse
estado é conhecido. Atribuir as duas parcelas ao bloco misto faz com que
a distribuição local respeite as contagens desse bloco para ambas.
Qualquer atribuição global continua a ser uma solução local admissível.
Nos restantes pares mantém-se a contagem anterior. No fim, divide-se
a soma por dois e arredondam-se os limites para dentro.

## Testes

Executar `python -B bench_lsr_fixed.py` e `python -B -m unittest discover`.
A enumeração independente cobre 196 608 atribuições em três ordens.
Estreitaram-se 64 intervalos, nenhum alargou e nenhum excluiu extremos
possíveis. Ainda há 468 intervalos conservadores. A direção da mudança
ficou determinada em 15 136 grupos nos dois métodos. Em 60 simulações
de 600 linhas, dois intervalos estreitaram e todos incluíram a diferença
observada. Neste último ensaio só se conhece uma atribuição por simulação.

A análise exige todos os recibos verificados. Não fornece pontuações
parciais nem demonstra uma melhoria de pesos. A recolha e os critérios
de promoção permanecem inalterados.
