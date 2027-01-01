# Que ganho se pode atribuir à execução numérica?

O teste de tradução mistura seleção de instruções e cálculo do resultado. Um total de acertos por modelo não identifica a família que melhorou. O diagnóstico `execution_delta` recebe as linhas de um único split já verificado e contagens de comparações emparelhadas nas mesmas perguntas. Não reconstrói previsões.

Se a referência acertou B perguntas, a candidata acertou C e houve R regressões, então G = C − B + R perguntas passaram de erradas a certas. Nas restantes N − G − R perguntas a classificação manteve-se. Para maximizar a variação num subconjunto de tamanho K, escolhem-se primeiro os ganhos, depois os casos sem alteração e por fim as perdas inevitáveis. Para obter o mínimo trocam-se perdas e ganhos e inverte-se o sinal. Os dois extremos são atingíveis quando só se conhecem estas contagens.

## Validação

Nesta pasta, executar `python -B bench_execution_bounds.py` e `python -B -m unittest -q test_execution_bounds test_v45_semantic_audit`. A referência usa os dois totais sem emparelhar as regressões. Uma enumeração independente percorre todos os padrões de acertos e erros para 2 a 7 perguntas e todos os tamanhos de subconjunto não vazio e próprio.

| Método | Intervalos exatos | Demasiado largos | Excluem valores possíveis |
| --- | ---: | ---: | ---: |
| Totais separados | 1 007/1 519 | 512 | 0 |
| Transições emparelhadas | 1 519/1 519 | 0 | 0 |

## Interpretação

Num exemplo de dez perguntas com sete menus e três cálculos, passar de três para quatro acertos sem regressões restringe a variação nos cálculos de [−3, 3] para [0, 1]. Um único ganho num menu é compatível com os dados. Um único ganho num cálculo também é compatível. Para distinguir estes casos são necessários resultados por família ou um teste numérico independente.

O diagnóstico exige a validação prévia da linhagem, dos hashes, da correspondência das linhas e da definição das regressões. Não certifica ausência de contaminação, não altera critérios de treino e não promove modelos.
