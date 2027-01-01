# SWAP com palavras identificadas pelo nome

O [ensaio de escolha](SWAP-CHOICE.md) mostrou uma preferência pela
primeira opção. Cada modelo escolheu a esquerda em 43 de 48 respostas
sobre a palavra baixa. A cópia isolada acertou em 24 de 24 casos.
Para testar se há seleção por nome, a ferramenta separa o registo em
duas palavras e apresenta apenas os campos. Pede um de cada vez.
O modelo não recebe o registo completo nem tem de executar a rotação.

Exemplo didático para o registo 0xA123004B

| Campos | Pedido LOW | Pedido HIGH | Resultado recomposto |
|---|---|---|---|
| LOW=004B, HIGH=A123 | 004B | A123 | 004BA123 |
| HIGH=A123, LOW=004B | 004B | A123 | 004BA123 |

Uma estratégia de copiar a primeira posição acerta em duas perguntas
de quatro, mas não permite reconstruir o resultado em nenhuma ordem.
Uma estratégia de copiar sempre LOW acerta em ambas as perguntas LOW
e falha em ambas as HIGH. O critério conjunto exige as quatro respostas
exatas no mesmo operando. A ferramenta só combina respostas completas
e corretas na mesma ordem de apresentação. O primeiro erro é atribuído
a LOW e depois a HIGH, por ordem de construção do resultado. Esta
convenção não descreve a sequência interna do raciocínio.

## Reprodução e limites

Executar `python -B -m unittest discover` nesta pasta. A verificação
compara a separação por bytes com quociente e resto para 256 registos.
Há 256 combinações dos quatro estados de resposta em oito operandos.
A operação de referência segue o [manual Motorola, p. 4-185](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf).
O controlo da posição segue a questão estudada por
[Pezeshkpour e Hruschka](https://arxiv.org/abs/2308.11483).

Usar `evaluate(xs, make_rows(xs), generate, check)` com os 24 operandos
congelados do ensaio anterior. Conservar Qwen2.5-Coder-1.5B-Instruct
na revisão `83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 duplo, FP16,
com e sem o mesmo adaptador, HEX_SYSTEM, dois EOS e 16 tokens de limite.
O gerador síncrono recebe apenas a variante e quatro perguntas e devolve
as respostas pela mesma ordem com terminação verificada e métricas do lote.
A precedência das variantes e a sequência dos pedidos alternam entre grupos.
A e B usam ordens opostas por registo, com dois alvos de cada lado por lote.

A auditoria não encontrou perguntas iguais ou colisões de operandos SWAP,
incluindo inversos, nas 400 linhas dos quatro lotes conhecidos. Não cobre
o pré-treino. O hash integral dos pesos base não foi revisto. O conjunto
foi reutilizado para diagnóstico, sem treino nem admissão de exemplos.
A comparação entre variantes usa as mesmas perguntas. Face ao ensaio
anterior também mudam o enunciado e a presença do registo original.
Não é possível atribuir uma diferença entre ensaios apenas aos rótulos.

## Medições de 1 de janeiro de 2027

| Medida | Base | Adaptador |
|---|---:|---:|
| LOW à esquerda | 23/24 | 23/24 |
| LOW à direita | 24/24 | 23/24 |
| LOW nas duas ordens | 23/24 | 22/24 |
| HIGH à esquerda | 23/24 | 23/24 |
| HIGH à direita | 22/24 | 22/24 |
| HIGH nas duas ordens | 22/24 | 22/24 |
| Acerto nas quatro perguntas | 21/24 | 21/24 |
| Resultado recomposto por ferramenta | 44/48 | 43/48 |
| Primeira falha em LOW | 1/48 | 2/48 |
| Primeira falha em HIGH | 3/48 | 3/48 |

| Lote | P50 em ms | P95 em ms | P50 do primeiro passo em ms | Tokens/s |
|---|---:|---:|---:|---:|
| Base HIGH A | 1014,85 | 1047,86 | 228,86 | 17,95 |
| Base HIGH B | 1022,68 | 1048,02 | 231,22 | 17,57 |
| Base LOW A | 1025,22 | 1117,79 | 236,42 | 18,39 |
| Base LOW B | 1024,75 | 1118,41 | 228,93 | 18,61 |
| Adaptador HIGH A | 1087,49 | 1107,47 | 228,86 | 16,78 |
| Adaptador HIGH B | 1099,17 | 1122,47 | 228,19 | 16,48 |
| Adaptador LOW A | 1091,49 | 1142,79 | 226,73 | 17,32 |
| Adaptador LOW B | 1096,88 | 1145,21 | 230,68 | 17,52 |

O P95 e o P99 correspondem ao máximo de seis lotes por linha. A reserva
máxima da GPU durante o ensaio foi de 2418 MiB. As 192 respostas após
aquecimento demoraram 76,607 s, incluindo verificações de prioridade. Os
tempos de geração por lote excluem a preparação dos campos e não medem
a latência do chat.

## Decisão

Na palavra baixa em ambas as ordens, a base passou de 4 para 23 em 24
e o adaptador de 5 para 22 em 24, face à escolha anterior. Não houve
escolha sistemática de uma posição nos pares. Na base, três valores
errados estavam fora das duas opções e uma resposta falhou o formato.
Com adaptador houve três valores fora das opções e duas falhas de formato.

Na comparação emparelhada das quatro respostas, houve um ganho e uma
regressão com o adaptador, e 22 casos sem alteração. O adaptador teve
P50 mais alto nas quatro condições e menos um resultado recomposto
corretamente. Não há benefício demonstrado que justifique promoção.

O teste mede a seleção de palavras previamente separadas. Não prova
que o modelo extraia os bits ou execute SWAP sem ajuda. Para distinguir
o efeito dos nomes do efeito de remover o registo, testar a adição de
LOW e HIGH às mesmas opções da pergunta original, mantendo o registo,
as duas ordens e o restante texto. Conservar este conjunto só para
diagnóstico e reservar entradas inéditas para avaliar transferência.
