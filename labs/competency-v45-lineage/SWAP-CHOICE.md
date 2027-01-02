# SWAP e escolha da palavra baixa

A primeira divergência em [SWAP-HEX](SWAP-HEX.md) ocorreu sempre na
palavra baixa. O [manual Motorola, p. 4-185](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf)
permite verificar a referência por uma troca das duas palavras.
Este ensaio isola apenas os 16 bits baixos antes da operação.

O modelo recebe a mesma pergunta hexadecimal e duas opções sem rótulos.
A ferramenta fornece as duas palavras e varia a ordem. Para 0xA123004B,
por exemplo, as alternativas são [004B, A123] e [A123, 004B]. Só conta
como acerto nas duas ordens a resposta exata 004B em ambas. Uma escolha
fixa à esquerda ou à direita obtém metade dos itens isolados e zero pares.
Uma falha de formato, um terceiro valor ou falta de terminação impedem o
acerto do par. Nunca se trunca ou corrige a resposta.

## Reprodução

Na pasta deste laboratório executar `python -B -m unittest discover`.
Há testes de referência por bytes para 256 registos e de 36 combinações
de respostas em oito operandos. As verificações cobrem ordens trocadas,
posição fixa, escolha da palavra alta, dados incompletos, limites,
interrupção, valores não finitos e colisões entre registos inversos.

Para a avaliação local usar os 24 operandos congelados e a revisão
`83c0546c452cd88e9908dcfa0968418d5e3da467` do Qwen2.5-Coder-1.5B-Instruct
com NF4, cálculo FP16, com e sem o adaptador de referência. Aplicar
`evaluate(xs, make_rows(xs), generate, check)` com o gerador local,
`HEX_SYSTEM`, o contrato dos dois EOS e o limite de 16 tokens do ensaio
anterior. Só os textos das perguntas entram no gerador. Há duas ordens
por registo, equilibradas em cada lote de quatro, e um controlo de cópia
por registo. O controlo usa palavras diferentes das duas metades de
qualquer registo do conjunto. As variantes alternam a precedência em
cada grupo. Os tempos por lote excluem a preparação das opções.

A verificação do conjunto de avaliação abrange 400 linhas de quatro
lotes conhecidos. Não houve colisões diretas ou inversas de operandos
SWAP, nem repetição literal de perguntas. A composição do pré-treino e
o hash integral dos pesos base continuam por verificar. Não há treino,
alteração do encaminhamento ou admissão de exemplos nesta experiência.

## Controlo do viés de posição

[Pezeshkpour e Hruschka](https://arxiv.org/abs/2308.11483) estudaram
a sensibilidade à ordem de opções em perguntas de escolha múltipla.
A comparação aqui usa as palavras diretamente e mantém as duas ordens
para cada entrada. Um acerto isolado admite uma escolha por posição.
O acerto nas duas ordens ainda pode refletir cópia do sufixo do registo.
Não demonstra a execução de SWAP nem uma mudança nos pesos.

No controlo sintético com oito registos, um gerador que escolhe sempre
a esquerda obtém 8/16 nas perguntas individuais e 0/8 nos pares.
Escolher sempre a direita dá o mesmo resultado. O gerador que escolhe
os quatro dígitos finais obtém 16/16 e 8/8. O que escolhe os quatro
primeiros obtém 0/16 e 0/8. O teste separa estas quatro estratégias.

## Resultados de 1 de janeiro de 2027

| Medida | Base | Adaptador |
|---|---:|---:|
| Palavra baixa sem opções, referência hexadecimal anterior | 0/24 | 0/24 |
| Cópia isolada | 24/24 | 24/24 |
| Alvo à esquerda | 23/24 | 24/24 |
| Alvo à direita | 4/24 | 5/24 |
| Acerto em ambas as ordens | 4/24 | 5/24 |
| Escolheu sempre a opção à esquerda | 19/24 | 19/24 |
| Escolheu sempre a palavra alta | 1/24 | 0/24 |
| Respostas fora das opções | 0/48 | 0/48 |

Na comparação emparelhada do acerto nas duas ordens, o adaptador
ganhou dois casos, perdeu um e manteve 21. As duas variantes escolheram
a esquerda em 43/48 respostas. Mostrar sempre a palavra baixa primeiro
teria produzido 100% com o adaptador. A alteração de posição reduziu
esse valor para 20,8%. A cópia isolada funcionou em todos os controlos,
mas essa capacidade foi insuficiente para selecionar a palavra pedida.

| Geração por lote | P50 (ms) | P95 (ms) | Primeiro passo P50 (ms) | Tokens/s |
|---|---:|---:|---:|---:|
| Base A | 1045 | 1087 | 240 | 18,14 |
| Base B | 1016 | 1072 | 225 | 18,77 |
| Base cópia | 1008 | 1066 | 225 | 18,15 |
| Adaptador A | 1085 | 1140 | 229 | 17,02 |
| Adaptador B | 1080 | 1127 | 228 | 17,56 |
| Adaptador cópia | 1080 | 1154 | 226 | 16,90 |

A e B são lotes espelhados. Cada um contém dois alvos de cada lado.
O P95 e o P99 são o máximo dos seis lotes por linha. A avaliação
das 144 respostas após aquecimento demorou 56,635 s com as verificações
de prioridade. A reserva máxima da GPU foi 2438 MiB. Medir um par
requer duas gerações. O tempo das gerações não mede a latência do chat.

A hipótese de seleção fiável com opções foi rejeitada. O resultado
depende da representação e não demonstra melhoria dos pesos. As opções
foram preparadas por ferramenta. Não se mediu uma operação SWAP completa.
No ensaio seguinte, isolar o efeito da posição usando duas palavras
com nomes de campos explícitos e testar o pedido de cada campo nas duas
ordens, sem opções adicionais. Incluir um controlo de escolha por nome
e manter o conjunto fora do treino.
