# NEO · Controlo de paridade na avaliação M68K

Em LSR.W #1,D0, C recebe o bit 0 original. Um lote em que todos os operandos têm a mesma paridade permite repetir a primeira etiqueta sem calcular o deslocamento. Nos 300 lotes sintéticos, a repetição acertou 600/600 nos exemplos originais e 300/600 em pares que diferem apenas no bit 0. Excluir ambas as palavras se uma já tiver sido usada. A medição caracteriza o teste e deixa a aprendizagem do modelo por demonstrar.

## Método

A referência é o [manual de programação M68000, pp. 4-113 e 4-114](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf). A contagem imediata é um. A experiência só avalia C, sem generalizar a contagens variáveis ou ao estado completo do processador.

O teste público gera 300 lotes artificiais com oito exemplos de treino, um de validação e um de teste desta operação por lote. Os 3 000 operandos de 16 bits são distintos. Metade dos lotes tem C igual a zero e a outra metade tem C igual a um. O equilíbrio global esconde a previsibilidade dentro de cada lote.

A referência C reconstrói o resto a partir da palavra deslocada. O teste compara as 65 536 palavras possíveis com a implementação Python. Por exemplo, 0x8000 e 0x8001 produzem o mesmo resultado deslocado, com valores de C diferentes. Adicionar 0x10000 preserva a palavra e não fornece um exemplo independente.

O diagnóstico aplica o mesmo preditor aos dois exemplos originais e a dois controlos por lote. Os controlos excluem as palavras anteriores, variam os bits altos entre pares e preservam os outros 31 bits dentro de cada par. A referência acertou 600/600 controlos. A ordem baralhada deve ser preservada numa futura inferência sem expor ao modelo a posição no par. A ordenação interna de compare serve apenas para calcular a estatística.

## Reprodução isolada

Executar no diretório deste documento com Python 3 e um compilador C11.

```sh
python3 -B -m unittest discover
work=$(mktemp -d) || exit 1
cc -std=c11 -O2 -Wall -Wextra -Werror lsr_reference.c -o "$work/neo-lsr-ref"
python3 -B bench_lsr_pairs.py "$work/neo-lsr-ref"
```

O ensaio público é sintético e independente de ficheiros privados. Para um diagnóstico local, confirmar a linhagem, verificar a impressão digital do gerador, regenerar os lotes, validar a composição e a ordem com verify_batch e extrair apenas a operação indicada. Fornecer a controls as palavras de todos os bancos e exclusões disponíveis. Uma cadeia estrutural sem prova independente da raiz continua insuficiente para admitir o conjunto. Não atribuir ao modelo o resultado do preditor, nem deduzir de pontuações agregadas quais foram os acertos.

Os ficheiros são experimentais. Para desfazer a alteração basta reverter o commit. A experiência não altera o currículo, as tarefas ou os critérios de promoção.
