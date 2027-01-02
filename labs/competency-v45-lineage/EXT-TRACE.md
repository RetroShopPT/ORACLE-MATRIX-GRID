# NEO · Primeira divergência em EXT.L e SXTH

Hipótese de 30/12/2026 sobre a base `6c09f5c945938a801120a6363e739b3c1910bdc4`.
Um resultado de destino, por si só, não identifica o primeiro passo incorreto.
O diagnóstico opcional recebe uma linha de execução V45 com rótulo previamente
verificado e quatro números explícitos. Compara a palavra baixa, o sinal, a
metade superior de preenchimento e o destino de 32 bits, por esta ordem.
Devolve separadamente o acerto final e a primeira diferença observada.
Com um único inteiro devolve `unknown` para a etapa, mesmo que o valor esteja
certo. Rejeita dados inválidos. Estes passos são um exercício aritmético.
Não descrevem a execução interna do processador ou o raciocínio de um modelo.

Para `0x12348000` espera-se `(0x8000, 1, 0xffff, 0xffff8000)`.
Um destino `0x8000` pode resultar de falha na leitura do sinal, no preenchimento
ou na escrita. Os três contraexemplos estão nos testes. Para `0xface7fff`,
indicar sinal 1 e escrever 32767 dá um resultado correto com um passo errado.

## Reprodução

Na pasta deste documento, com Python 3.12.16 e GCC 14.2.0, execute

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror ext_reference.c -o ext_reference
python3 -B bench_ext.py ./ext_reference --baseline
python3 -B bench_ext.py ./ext_reference
python3 -B -m unittest discover
```

O binário local de teste só deve ser o compilado a partir desta fonte.
O cálculo em C usa subtração em inteiros com sinal e conversão para uint32_t.
Houve concordância com o destino V45 nas 65 536 palavras. Os testes usam também
a descodificação de dois bytes com sinal. Referências de semântica
[M68000PRM, EXT](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=210)
e [A64 SXTH, variante W](https://www.scs.stanford.edu/~zyedidia/arm64/sxth_sbfm.html).
Âmbito limitado ao destino. Sem CCR, execução nativa ARM64 ou emulação M68K.

## Resultado isolado

Os dois percursos usam a mesma linha e a mesma observação. O inicial aplica
`keys` à resposta final. O experimental valida a linha com `keys` e compara
os passos explícitos. São 256 palavras distintas e seis observações por palavra,
incluindo uma sem erro, quatro com erro no destino e uma com erro encoberto.
SHA-256 do lote sintético
`3f4c5d9cd5ffde70a7a37d752d2bfeb6c0514468ef88d0596e270148e2a9964e`.

| Medida | Inicial | Diagnóstico |
|---|---:|---:|
| Destinos considerados corretos | 512/1536 | 512/1536 |
| Primeiras divergências localizadas | 0/1280 | 1280/1280 |
| Erros encobertos detetados | 0/256 | 256/256 |
| Falsos alertas | 0/256 | 0/256 |
| P50 por lote | 5,173 ms | 7,668 ms |
| P95 por lote | 7,253 ms | 9,084 ms |

31 medições alternadas por percurso, sem geração de casos nem compilação.
A comparação direta não fornece localização. O diagnóstico requer mais dados
e tem custo adicional. Manter apenas para avaliação. Passaram os 15 testes
anteriores e os oito novos, incluindo 512 variantes com falhas em cascata e
palavras baixas disjuntas do lote medido. O ensaio exaustivo cobre também essas
palavras e não é um conjunto reservado para avaliar modelos.

Casos originais sintéticos para regressão apenas. Sem treino, admissão, alteração
de critérios ou integração. Próximo passo condicionado à proveniência e separação
dos bancos reais. Medir respostas diretas e estruturadas no mesmo conjunto,
contabilizando ausência de passos separadamente. Para reverter, retirar os cinco
ficheiros adicionados. O verificador anterior mantém-se intacto.
