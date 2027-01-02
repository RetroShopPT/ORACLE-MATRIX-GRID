# Limites do desempenho em pares LSR.W

Um par contém dois operandos que diferem apenas no bit menos significativo.
O objetivo é medir a variação do número de pares com as duas respostas corretas.
Os recibos agregados por bloco não identificam as respostas individuais.

Para um par com 0, 1 ou 2 acertos, a diferença entre o indicador de dois
acertos e o de dois erros é, respetivamente, −1, 0 ou 1. Logo a variação
dos pares com dois acertos é a variação de acertos individuais mais a
variação dos pares com dois erros. Aplicamos o mesmo método aos erros,
trocando os ganhos pelas regressões, e intersectamos os intervalos.
O formato exato fica fora desta métrica.

## Reprodução

Na pasta deste laboratório, executar `python -B bench_lsr_complement.py`
e `python -B -m unittest discover`. O comparador é o método anterior
com `assign_fixed=True`. A referência enumera os quatro estados conjuntos
por linha em três ordens de oito operandos e agrupa os resultados observáveis.

| Métrica sintética | Anterior | Intersecção |
|---|---:|---:|
| Extremos exatos em 30 000 grupos | 29 532 | 29 600 |
| Sinal estrito demonstrável | 15 136 | 15 136 |
| Exclusões indevidas | 0 | 0 |

A primeira divergência passa de [−1, 1] a [−1, 0], igual à enumeração.
Em 60 simulações adicionais com 600 linhas, os intervalos mantêm-se iguais
e incluem o resultado observado. A segunda passagem tem custo adicional.
Não há evidência de vantagem à escala real nem de aprendizagem do modelo.

Uso opcional em análise isolada. A função pública verifica os recibos e só
devolve limites após os 30 blocos. O chamador valida o plano e a origem
dos hashes. Para voltar ao método anterior basta usar `partner_delta`.
