# NEO · Diferença entre pares completos em LSR.W #1

O mesmo total de acertos pode corresponder a números diferentes de pares
completos. Com quatro entradas na ordem 0, 1, 2, 3, acertar em 0 e 1
completa um par. Acertar em 0 e 2 deixa ambos incompletos. Subtrair
dois mínimos individuais não permite concluir que houve melhoria.

## Método

A referência usa o mínimo por emparelhamento e o máximo global de metade
dos acertos, arredondado para baixo. Subtrai o máximo de uma série ao
mínimo da outra para obter o limite inferior da diferença, e vice-versa.

O candidato mantém o mínimo e limita o máximo por fluxo. Cada bloco tem
uma cópia emissora e outra recetora, com capacidade igual aos acertos.
Cada par permite enviar uma unidade em cada direção entre os blocos dos
seus membros. Um par interno contribui duas unidades na mesma direção
entre as cópias do bloco. Toda a atribuição real de pares completos é
um fluxo viável de valor duplo. O fluxo máximo dividido por dois e
arredondado para baixo limita o total. A relaxação admite fluxos sem
reciprocidade, pelo que o máximo pode ser inatingível.

Cada novo par completo exige pelo menos uma resposta que passou a correta.
Duas dessas respostas no mesmo par só o podem completar uma vez.
Subtrair o mínimo de pares com duas mudanças positivas ao total de mudanças
positivas dá um segundo limite superior. Para as regressões aplica-se o
mesmo argumento em sentido inverso. Intersetam-se os limites. Esta análise
abrange a correção total. Os recibos não identificam as mudanças de formato
exato por linha.

## Reprodução e limites

Executar `python -B bench_lsr_pair_delta.py` e `python -B -m unittest discover`
nesta pasta. Para cada uma de três ordens de oito linhas, o ensaio enumera
as 65 536 atribuições de quatro estados por linha, em blocos de duas.
Agrupa-as pelos totais observáveis. A referência recuperou os extremos
exatos em 7 710 de 30 000 grupos e o candidato em 21 621. O intervalo
ficou mais estreito em 14 631 grupos e nunca se alargou. Nenhuma
atribuição ficou de fora. O sinal ficou determinado em 8 376 grupos com a
referência e em 11 952 com o candidato. Os grupos têm peso igual.

`paired_delta` valida os recibos e as âncoras externas antes do cálculo.
Enquanto faltar algum dos 30 blocos, devolve None. Um intervalo que
inclua zero é inconclusivo quanto à direção estrita da diferença.
A validação sintética não mede aprendizagem, latência ou desempenho
do modelo. Não altera o plano congelado, os recibos ou a decisão de
promoção. Para reverter basta omitir a chamada de diagnóstico.
