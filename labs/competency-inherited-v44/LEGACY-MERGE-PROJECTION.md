# NEO — qualificação parcial da substituição de um campo V42 (29/12/2026)

Hipótese única: a pergunta sintética V42 de substituição de quatro
bits num inteiro uint32 admite uma projeção própria verificável.
Preserva-se o valor fora do campo; a origem contribui apenas com os
quatro bits baixos. A identidade retém a posição do campo, o valor
preservado e o nibble; não confunde resultados numericamente iguais
com operações equivalentes. Exige domínio, família, frase completa,
posição LSB=0, amplitude de quatro bits, intervalo 0..28, entradas
uint32 e etiqueta decimal canónica. A referência C percorre todos os
32 bits individualmente, sem a máscara de substituição do candidato.

Exemplos sintéticos: substituir os bits 31..28 de 0xffffffff por
zero dá 0x0fffffff; inserir 0xf nessa posição de zero dá 0xf0000000.
Alterar os bits que vão ser substituídos, ou os bits superiores ao
nibble de origem, não altera a projeção. Alterar a posição ou um bit
preservado altera a identidade. Estes casos não são um conjunto de
avaliação de modelo. A operação é uma expressão sintética, não uma
alegação de que existe uma instrução nativa de bitfield no MC68000.

## Resultado medido, mesmos três ficheiros fixados (WINDOWS-01)

| Fonte | Linhas M68K | Reconhecidas antes | Reconhecidas depois | Desconhecidas depois |
|---|---:|---:|---:|---:|
| V42 banco 1 | 10 000 | 1 500 | 2 500 | 7 500 |
| V42 banco 2 | 10 000 | 1 500 | 2 500 | 7 500 |
| Dataset V1 legado | 1 200 | 0 | 0 | 1 200 |
| Total | 21 200 | 3 000 | 5 000 | 16 200 |

Baseline: projeções nativas anteriores e carry16-in1 da etapa anterior,
com 2 000 etiquetas carry novamente verificadas na referência C.
Candidato: 2 000 etiquetas adicionais verificadas independentemente,
zero divergências, gramáticas ou etiquetas rejeitadas na família.
Por banco, 999 e 1 000 chaves distintas, não somadas como exercícios
únicos interbancos. Cobertura diagnóstica cumulativa 14,15% → 23,58%
(5 000/21 200). Continuam 16 200 incógnitas bloqueantes e a raiz sem
âncora independente; não se certifica disjunção ou admissão.

Tempo agregado da projeção baseline 212,712 ms; candidato com
referência executável 281,523 ms (uma execução, não P50/P95);
o custo adicional é de verificação, não diminuição da latência.
Percurso isolado total 9,440 s incluindo compilação, leitura e testes.
73/73 testes no Linux x86_64 de desenvolvimento e Windows x64:
8 novos e 65 regressões; 4 821 casos sintéticos C novos, mais 2 000
etiquetas locais novas. Não foi um job GRID.

Não se publicam linhas dos bancos, chaves, respostas concretas,
dados privados ou caminhos locais. Nenhum modelo foi carregado,
avaliado ou treinado; nenhum ganho de pesos ou latência Morpheus
demonstrado. Nenhuma alteração de produção, gates ou currículo.
Rollback: descartar a experiência isolada. Próximo passo: outra
gramática independente (extração de campo), sem repetir esta família,
com prova de proveniência antes de qualquer proposta de holdout.
