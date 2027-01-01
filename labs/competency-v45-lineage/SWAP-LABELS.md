# SWAP com rótulos e registo visível

O [teste com campos separados](SWAP-NAMED.md) alterou o enunciado e
retirou o registo completo. Para medir o efeito de acrescentar rótulos,
partimos da [pergunta de escolha original](SWAP-CHOICE.md). Mantemos
o mesmo registo hexadecimal, a pergunta sobre a palavra baixa antes da
rotação, a pontuação, a ordem e os valores. A única alteração ao texto
é a inserção de `LOW=` e `HIGH=` imediatamente antes das palavras.

| Exemplo didático | Opções originais | Opções rotuladas | Resposta exigida |
|---|---|---|---|
| 0xA123004B | [004B, A123] | [LOW=004B, HIGH=A123] | 004B |
| 0xA123004B | [A123, 004B] | [HIGH=A123, LOW=004B] | 004B |

A ferramenta identifica as palavras e já indica qual delas é a baixa.
O modelo seleciona e copia o valor. Responder LOW ou LOW=004B falha o
formato. Uma resposta sem terminação verificada falha mesmo que o texto
pareça correto. O acerto nas duas ordens exige duas respostas exatas.
Escolher sempre o primeiro valor acerta em metade das perguntas e falha
todos os pares. O teste não mede a execução independente de SWAP.

## Método

A verificação de posições segue o problema estudado por
[Pezeshkpour e Hruschka](https://aclanthology.org/2024.findings-naacl.130/).
Para duas opções bastam as duas ordens possíveis. A alteração dos
rótulos afeta também a tokenização, pelo que o teste não isola o
significado linguístico de cada rótulo.

Usar `python -B -m unittest discover` nesta pasta. Para executar o
diagnóstico em ambiente local autorizado, chamar
`run_labels(xs, labelled_rows(xs), generate, check, prior)`.
O argumento prior recebe as pontuações originais indexadas por variante.
Usar o mesmo gerador síncrono do ensaio de escolha, com HEX_SYSTEM,
dois EOS, limite de 16 tokens, quatro perguntas por lote e descodificação
determinística. Só as perguntas e a variante entram no gerador.
Manter Qwen2.5-Coder-1.5B-Instruct na revisão
`83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 duplo, FP16, com e
sem o mesmo adaptador. A e B invertem a posição em cada registo.
Cada lote contém dois alvos de cada lado. A ordem de execução dos lotes
e das variantes alterna a cada quatro registos.

Verificar a impressão digital das perguntas originais, incluindo os
controlos de cópia já medidos. Usar os resultados arquivados desses
controlos sem os repetir. Os 24 operandos estão congelados. A auditoria
das 400 linhas conhecidas não encontrou coincidências de perguntas
nem de operandos SWAP diretos ou inversos. A composição do pré-treino e
o hash integral dos pesos base continuam por verificar. Este conjunto
serve apenas para diagnóstico e fica excluído do treino.

## Como comparar os resultados

Para a comparação base/adaptador, as duas variantes são emparelhadas por
operando. Para a comparação com a pergunta original, só há contagens
agregadas. Se havia A acertos em N e agora há B, a interseção dos acertos
fica entre max(0, A+B-N) e min(A, B). Subtrair a interseção a B dá os
ganhos e subtraí-la a A dá as perdas. O teste enumera todos os 21 844
pares de conjuntos de respostas binárias para tamanhos de 1 a 7.
Uma subida na contagem não basta para garantir ausência de regressões.

## Medições de 1 de janeiro de 2027

| Medida em 24 registos | Base | Adaptador |
|---|---:|---:|
| Acerto nas duas ordens sem rótulos, referência arquivada | 4 | 5 |
| Alvo à esquerda | 0 | 0 |
| Alvo à direita | 0 | 0 |
| Acerto nas duas ordens | 0 | 0 |
| Sempre a esquerda | 0 | 0 |
| Sempre a direita | 0 | 0 |
| Sempre a palavra alta | 0 | 0 |
| Pelo menos uma resposta fora das opções | 24 | 24 |

| Lote | P50 em ms | P95 em ms | P50 do primeiro passo em ms | Tokens/s |
|---|---:|---:|---:|---:|
| Base A | 1018,64 | 1412,83 | 233,43 | 11,64 |
| Base B | 483,42 | 1409,70 | 232,27 | 13,20 |
| Adaptador A | 445,61 | 1350,88 | 225,64 | 12,68 |
| Adaptador B | 451,23 | 1542,07 | 238,42 | 12,40 |

O P95 e o P99 correspondem ao máximo de seis lotes por linha. A reserva
máxima da GPU durante o ensaio foi de 2438 MiB. As 96 respostas após
aquecimento demoraram 33,126 s, incluindo verificações de prioridade. Os
tempos de geração por lote excluem a preparação dos campos e não medem
a latência do chat.

## Primeira divergência

Em ambas as variantes, 24 respostas com o alvo à esquerda e 24 com o
alvo à direita falharam o formato. Todas terminaram, mas nenhuma
cumpriu o contrato de quatro dígitos hexadecimais em maiúsculas.
Os limites coincidem neste caso. Perderam-se exatamente quatro pares
na base e cinco no adaptador face à condição sem rótulos. Não houve
ganhos. Base e adaptador falharam os mesmos 24 pares.

A regressão ocorre antes da comparação numérica. A primeira medição
só conserva as categorias de erro. Não permite determinar que texto
foi gerado, nem atribuir os 96 erros a uma causa semântica específica.
Tempos menores para respostas inválidas não justificam uma otimização.

## Controlo em entradas inéditas

Para distinguir nomes de valores e de outras respostas inválidas,
`inspect_formats(xs, generate, check)` apresenta os mesmos oito novos
registos com e sem os rótulos, nas duas ordens. O ensaio mantém as
variantes anteriores, alterna a precedência das condições e só devolve
categorias e métricas agregadas. O avaliador não extrai nem repara
valores dentro de respostas fora do formato. O conjunto é gerado
antes da inferência com o seguinte código.

```python
import hashlib

xs = [int.from_bytes(hashlib.sha256(
    ("swap-label-form-01-" + str(i)).encode()).digest()[:4], "big")
    for i in range(8)]
```

Também foram excluídos os registos inversos dos 24 casos anteriores
e as colisões com os quatro lotes conhecidos. São 32 perguntas por
variante. Os resultados deste controlo ficam separados da avaliação
principal. Não reutilizar estes exemplos para treino.

| Respostas em 16 perguntas por condição | Base | Adaptador |
|---|---:|---:|
| Sem rótulos, quatro dígitos corretos | 11 | 11 |
| Sem rótulos, palavra alta | 5 | 5 |
| Com rótulos, quatro dígitos corretos | 0 | 0 |
| Com rótulos, apenas LOW | 14 | 14 |
| Com rótulos, LOW seguido de = e do valor correto | 1 | 1 |
| Com rótulos, outro formato inválido | 1 | 1 |

A geração e as verificações de prioridade demoraram 23,289 s após
aquecimento. A reserva máxima da GPU foi 2438 MiB. Na base, por lote
de quatro, P50/P95 de 1000/1014 ms sem rótulos e 436/1197 ms com
rótulos. No adaptador, 1079/1114 ms e 449/1309 ms respetivamente.
O P95 é o máximo de quatro lotes em cada condição.

Nos casos novos, a resposta dominante foi o nome do campo. O pedido
de escolha entre opções rotuladas permite que o modelo responda com
um nome, embora a especificação exija quatro dígitos. Os resultados
não permitem imputar essa forma às 96 respostas do primeiro ensaio.
Rejeitar esta variante. Não relaxar o avaliador nem substituir um nome
pela resposta calculada. Manter a extração determinística separada da
avaliação do modelo. O ganho anterior só foi observado no pedido de
cópia com os campos separados. Não houve treino ou promoção.
