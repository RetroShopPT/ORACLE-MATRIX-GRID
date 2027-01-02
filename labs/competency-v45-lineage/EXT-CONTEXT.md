# NEO V45 · Como isolar o sinal em EXT.L e SXTH

Um par numérico compara duas palavras baixas com o mesmo sufixo de
15 bits. Para testar o efeito de mudar apenas o bit 15 em dois enunciados
V45 de execução, também é preciso manter o processador, a metade superior
de D0 e o valor integral de D1. A redação segue o formato canónico de V45.
A representação decimal de D0 e a sua tokenização podem mudar.

Por exemplo, com o mesmo processador e D1, os valores 5 e 32773
produzem destinos de 32 bits iguais a 5 e 4294934533. A alteração de D1
no segundo exemplo mantém o resultado aritmético e invalida o controlo.
O mesmo acontece se o segundo D0 passar para 98309.

## Medição de 30/12/2026

Na base `4483091b92f6bc5b57d11374b8466fc4574e0484`, a métrica de pares
numéricos era correta. A nova opção `controlled=True` acrescenta
`sign_pair_context` após as mesmas exclusões. Primeiro exige a coincidência
conjunta dos três campos num par de linhas. Depois conta cada sufixo
uma vez, mesmo com linhas repetidas. Mantém as divisões independentes.

| Duas gerações sintéticas reconstruídas | Validação | Teste |
| --- | ---: | ---: |
| Palavras distintas após exclusões | 157 | 165 |
| Pares numéricos | 1 | 1 |
| Pares com o mesmo contexto | 0 | 0 |

Nos dois pares observados mudavam os três campos. Em 31 comparações
alternadas com Python 3.12.16 sobre as mesmas 4800 linhas de treino,
600 de validação, 600 de teste e 768 palavras de diagnóstico, a mediana
passou de 50,127 para 51,318 ms e o P95 de 79,975 para 93,070 ms.
O custo adicional mede a auditoria em memória. A comparação exclui
os ficheiros locais de prática e os bancos reservados. Não determina
a exposição efetiva do modelo, a qualidade da tradução ou a latência do chat.

## Reprodução e limites

Executar `python3 -B -m unittest discover` e
`python3 -B bench_ext_context.py` nesta pasta. O exemplo público tem
cinco linhas e demonstra os dois resultados. A bateria percorre os
32 768 sufixos em duas metades com 8192 pares controlados e 24 576
contraexemplos. É uma regressão sintética exclusiva da ferramenta.

Para repetir a comparação em material autorizado, chamar
`bench_ext_context.compare` com os argumentos de `coverage`, omitindo
`controlled`. Verificar previamente a origem e a cobertura de todas as
fontes. O módulo não distribui exemplos, não altera os bancos e mantém
a admissão desativada. Omitir a opção para obter o relatório anterior.
