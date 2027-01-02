# SWAP com dois identificadores de fim

A pergunta é se reconhecer o fim usado pelo tokenizador melhora a exatidão
em SWAP. O alvo é o conteúdo de D0. O [manual Motorola, p. 4-185](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf)
especifica a troca das duas palavras do registo. O ensaio exclui o CCR e
a execução de código nativo.

Usar o mesmo conjunto congelado de 24 operandos nas duas variantes,
com 72 perguntas por variante, sem expor as respostas ao gerador.
Comparar a referência de [SWAP-PAIRED-RUN](SWAP-PAIRED-RUN.md) com
a geração nova que admite também o EOS do tokenizador, como no
[controlo de cópia](COPY-BOUNDARY.md). Manter o PAD original, lotes
de quatro, limite de 16 tokens, ordem, modo guloso, quantização e
adaptador. Comparar a saída direta com duas perguntas separadas sobre
a palavra baixa e a alta, seguidas de recomposição determinística.

Aplicar `swap_diagnostics.classify` a cada evidência produzida pelo
descodificador verificado antes da agregação, com o alvo correspondente
e largura de 32 ou 16 bits. Uma saída completa pode continuar errada.
Os códigos separam terminação, formato, intervalo e valor numérico.
O primeiro desvio da decomposição é contabilizado pela ordem baixa, alta.
Guardar só contagens. Sem alterar o comparador, treino ou configuração.

Executar `python -B -m unittest discover` nesta pasta. Para 256 entradas,
o teste diferencial percorre três posições e cinco estados por posição.
Os 3 840 casos concordaram com o comparador original, incluindo a via
afetada e o primeiro desvio. Cada categoria foi exercitada 768 vezes.
O teste sintético mede a classificação das saídas.

## Resultado experimental de 1 de janeiro de 2027

Qwen2.5-Coder-1.5B-Instruct NF4, revisão
`83c0546c452cd88e9908dcfa0968418d5e3da467`, cálculo FP16.
O lote foi verificado contra 400 linhas dos quatro lotes conhecidos.
Não houve sobreposição de operandos SWAP, incluindo a ordem inversa.
A verificação não cobre o pré-treino. O hash integral dos pesos base
não foi recalculado.

| Via | P50 original / duplo (ms) | P95 original / duplo (ms) | Exatas original / duplo |
|---|---:|---:|---:|
| Base direta | 2541 / 2144 | 2620 / 2217 | 0 / 0 |
| Base decomposta | 5117 / 4340 | 5205 / 4448 | 0 / 0 |
| Adaptador direta | 2822 / 2360 | 2928 / 2428 | 0 / 0 |
| Adaptador decomposta | 5643 / 4735 | 5768 / 4827 | 0 / 0 |

Cada linha abrange os mesmos 24 casos. O tempo é o da geração por lote
após aquecimento. Há seis lotes por via, pelo que o P95 é o máximo.
A referência original foi medida anteriormente. A carga do sistema
pode variar. O tempo do cliente não foi medido.

O EOS 151643 sozinho deixou 144 respostas incompletas. Com 151643 e
151645 por chamada, todas terminaram em 151645. Todas as respostas
diretas eram números válidos mas incorretos. Na base, 23 palavras
baixas e 21 altas excederam 65535. Com o adaptador, 24 baixas e 24
altas excederam o limite. As restantes palavras estavam erradas.
A primeira divergência foi sempre na palavra baixa. Truncar esses
valores alteraria a tarefa e poderia ocultar o erro.

O resultado confirma a melhoria de terminação e mantém a rejeição
da hipótese de ganho de precisão neste conjunto. Não houve treino.
Num próximo ensaio isolado, testar uma representação hexadecimal de
oito dígitos, distinguindo cópia, extração, rotação e conversão por
ferramenta. Manter o mesmo limite e avaliar o custo completo.

