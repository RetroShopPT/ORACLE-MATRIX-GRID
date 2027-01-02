# v45 · Como distinguir instruções que coincidem num exemplo

Uma pergunta pede equivalência para todos os operandos. Se ambos os registos forem zero, ADD e SUB dão zero, tal como outras sete operações do catálogo. Escolher a primeira opção coincidente pode transformar uma ambiguidade num acerto acidental.

## Ensaio isolado

O avaliador recebe quatro índices no catálogo fixo de dez operações em `v45_semantic_audit.OPS` e observações independentes de dois registos de entrada e do resultado de 32 bits. Compara o resultado previsto por cada opção com todas as observações. Só identifica uma operação quando resta uma única opção. Uma contradição ou empate produz abstenção.

Para construir o controlo, excluir os dez conjuntos de opções conhecidos, sem depender da ordem. Dos 210 conjuntos de quatro operações restam 200. Em cada grupo, rodar as opções quatro vezes e variar o alvo pelas quatro posições em cada ordem. Os 3 200 casos representam 200 grupos relacionados. Cada operação aparece como alvo 80 vezes em cada posição.

| Observações por caso | Identificações corretas | Erros | Abstenções |
|---|---:|---:|---:|
| Registos a zero | 320 | 0 | 2 880 |
| Mesmos casos com segunda observação | 3 200 | 0 | 0 |

O par adicional (0x8123fedc, 0x7654ba98) produz dez resultados distintos. Por si só permite distinguir estes dez candidatos. Conservar a primeira observação permite também rejeitar evidência contraditória. O teste pressupõe que o alvo pertence ao catálogo, considera apenas o resultado e ignora flags. Não prova equivalência geral de código nem mede a precisão de um modelo.

## Reprodução

Na pasta deste ensaio, executar `python -B -m unittest -v` e repetir com `python -B -O -m unittest -v`. Confirmar que o teste C11 correu com `cc`. Esse teste compara 100 pares de fronteira, o par adicional e 4 096 pares pseudoaleatórios com a implementação em Python, num total de 41 970 resultados. Os dois percursos usam a mesma referência C para pontuar a seleção.

O ensaio é sintético e destina-se apenas ao diagnóstico. Antes de reutilizar os casos, verificar a linhagem, regenerar as exclusões e congelar o conjunto. Não usar os resultados de referência como entrada de um teste de modelo isolado.
