# SWAP com registos hexadecimais de largura fixa

O [manual Motorola, p. 4-185](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf)
define a troca das duas palavras do registo. O ensaio cobre D0 e exclui
o CCR. Num exemplo sintético para testes do código
de avaliação com 0x000A000D, a palavra baixa é 000D e a alta é
000A. A resposta direta deve ser 000D000A. A saída 00D perde um dígito
e a saída 000d viola o contrato. Em ambos os casos é proibido corrigir
a resposta antes de pontuar.

## Reprodução

Na pasta deste laboratório, executar `python -B -m unittest discover`.
Os testes comparam 256 operandos com uma referência por bytes e verificam
a posição de cada bit e do seu complemento em 64 casos adicionais.
Incluem falhas de formato, terminação, ordem e tamanho dos lotes.

Para a medição local, usar a ordem congelada de [SWAP-DUAL](SWAP-DUAL.md).
Preparar `rows = build(xs)` e `hrows = hex_rows(xs)`. Usar apenas
`HEX_SYSTEM` e as perguntas entregues a `generate`. Passar
`run_hex(xs, rows, hrows, generate, check, 4)` com o gerador local
já validado, os dois EOS da referência, PAD inalterado, descodificação
gulosa e limite de 16 tokens. Manter as verificações de prioridade,
recursos e exclusão mútua em todas as chamadas.

O alvo direto usa oito dígitos. Cada palavra usa quatro. O avaliador
exige terminação, formato ASCII exato e igualdade do valor. Converte
representações válidas para o comparador decimal existente. A via
assistida junta as palavras calculadas pelo modelo pela ordem baixa,
alta. A ferramenta não recebe os operandos para inferir ou completar
palavras em falta. A precisão direta mede a resposta do modelo.
A assistida inclui a recomposição determinística.

## Resultado de 1 de janeiro de 2027

A referência decimal arquivada e a variante hexadecimal usam o mesmo
Qwen2.5-Coder-1.5B-Instruct, revisão
`83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 com cálculo FP16,
com e sem o mesmo adaptador. A alteração abrange a representação na
entrada, a instrução de formato e a saída. Não isola o efeito de cada
uma destas variáveis. A auditoria dos quatro lotes conhecidos, com 400
linhas, não encontrou colisões SWAP diretas ou inversas. A composição
do pré-treino e o hash integral dos pesos base continuam por verificar.

| Via | P50 decimal → hex (ms) | P95 decimal → hex (ms) | Primeiro passo hex P50 (ms) | Tokens/s hex | Exatas decimal → hex |
|---|---:|---:|---:|---:|---:|
| Base direta | 2144 → 1824 | 2217 → 1880 | 238 | 19,66 | 0 → 0 |
| Base assistida | 4340 → 2051 | 4448 → 2702 | 229 | 17,99 | 0 → 0 |
| Adaptador direto | 2360 → 1964 | 2428 → 1994 | 228 | 17,96 | 0 → 0 |
| Adaptador assistido | 4735 → 3466 | 4827 → 3951 | 229 | 13,15 | 0 → 0 |

Cada via abrange os mesmos 24 casos, com seis lotes de quatro.
O P95 coincide com o máximo. A via assistida soma os tempos das duas
gerações sequenciais. O primeiro passo refere-se à geração inicial.
A carga entre medições pode variar. Estes tempos excluem o cliente.
Após aquecimento, a avaliação emparelhada passou de 100,217 para
76,227 s, incluindo verificações de prioridade. A classificação e
conversão das 72 respostas por variante ocuparam 0,928 ms na base e
0,725 ms com adaptador. A reserva máxima da GPU registada pelo
PyTorch durante o ensaio hexadecimal foi 2430 MiB.

Todas as 144 saídas terminaram. As 48 respostas diretas tinham formato
válido e valor errado. A primeira divergência foi sempre na palavra
baixa. Na base houve 21 erros de valor e 3 de formato nessa palavra.
Com adaptador houve 17 de valor e 7 de formato. A palavra alta foi
exata em 1/24 e 5/24, respetivamente. A recomposição ficou inválida
por formato em 3 e 8 casos. Os restantes valores recompostos estavam
errados. Não se demonstrou melhoria na tarefa completa.

Manter a hipótese rejeitada para uso ativo. No próximo ensaio de
diagnóstico, testar a seleção entre duas palavras apresentadas em
ordem contrabalançada, com controlo de cópia e erros de posição.
Separar a seleção pelo modelo da permutação feita por ferramenta.
Preservar o conjunto de avaliação fora do treino.
