# NEO · Exclusões de ADD.B na avaliação M68K

Em 30 de dezembro de 2026, a revisão de referência
`11eef7562e3acf85ca7a7c6aefbabada5d0794c2` já reconhecia a comutatividade
na análise de capacidade. A seleção de casos novos ainda comparava pares
ordenados. Além disso, o banco de perguntas só excluía textos iguais.

## Regra e limites

Para uma pergunta exclusivamente sobre o bit C de ADD.B, trocar os dois
bytes não altera o transporte. Por exemplo, 255 + 1 e 1 + 255 dão C igual
a 1. Já 2 + 254 também dá C igual a 1, mas é um par diferente. A ordem
continua relevante para empréstimos na subtração e para o destino completo
de uma operação que conserva bits superiores. Ver [manual da família
M68000, ADD](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=108).

O seletor usa a função canonical existente apenas para equivalências
reconhecidas. Aplica a mesma regra às exclusões, aos casos gerados e à
verificação final. Se duas linhas de regressão da origem se tornarem
equivalentes, rejeita o conjunto. Filtra regressões já presentes na
linhagem ou na prática sem as substituir. A presença no banco impede
considerar um caso inédito e por si só não demonstra exposição no treino.
Mantêm-se as quotas de duas perguntas por família e o mínimo de dez
regressões. A contagem das chaves distintas passa a refletir esta regra.

Na preparação, cada texto gerado conserva a sua projeção apenas durante
uma chamada. O projetor revisto depende exclusivamente do texto da pergunta.
Textos não reconhecidos dos bancos antigos mantêm apenas a exclusão
literal. A validação da origem e dos conjuntos anteriores continua
obrigatória. Esta alteração não admite dados, não altera o treino e não
certifica a independência de uma avaliação concreta.

## Comparação com dados sintéticos

Foram usados 32 pares com bytes distintos e as mesmas sementes nos dois
percursos. Cada par foi colocado, com os bytes trocados e bits altos
diferentes, numa origem de cada vez. São 192 combinações de origem e par.
A verificação independente lê as coordenadas selecionadas e compara os
bytes sem recorrer à função de normalização.

| Origem | Exclusões corretas antes | Depois |
| --- | ---: | ---: |
| Linhagem | 0/32 | 32/32 |
| Prática | 0/32 | 32/32 |
| Avaliações anteriores | 0/32 | 32/32 |
| Banco | 0/32 | 32/32 |
| Regressão da origem | 0/32 | 32/32 |
| Chaves adicionais | 0/32 | 32/32 |

Os 32 controlos sem colisão mantiveram o primeiro par nos dois percursos.
O projetor da experiência e uma segunda execução com o projetor de
operandos usado localmente para ADD.B deram as mesmas contagens. O teste
de integração falhava nas duas origens do banco, gerada e anterior.
A candidata passou os 186 testes, incluindo os 174 existentes. Na primeira
execução faltava configurar os executáveis de referência. Os testes
passaram após a compilação local e a indicação dos quatro caminhos.

## Tempos e reprodução

Linux x86-64, Python 3.12.16 e GCC 14.2.0. O ensaio inclui ficheiros
temporários, preparação simulada, seleção e releitura, com 1 024 perguntas
sintéticas e 100 medições após 10 aquecimentos. Usa dados de origem
simulados e uma função de resposta de teste. A verificação binária
exaustiva dos 65 536 pares por propagação bit a bit está na bateria
de regressão. Não se executou um emulador ou modelo neste ensaio.

| Percurso | P50 ms | P95 ms | P99 ms |
| --- | ---: | ---: | ---: |
| Referência | 4,981 | 6,562 | 9,246 |
| Candidata | 9,280 | 11,456 | 18,128 |

Num segundo ensaio emparelhado com o projetor local, o P95 passou de
13,895 para 16,626 ms. A preparação ficou mais lenta. O ganho observado
foi a deteção de contaminação sintética. Manter a alteração em laboratório.
Para recuar, usar os dois módulos de seleção e preparação da revisão de
referência em conjunto. Não sobrescrever conjuntos congelados.

Executar na pasta deste laboratório, com os mesmos dois ficheiros de teste
e o mesmo script de medição nas duas revisões.

```sh
python3 -B test_freeze_carry.py
python3 -B -m unittest test_freeze_carry test_prepare_carry
python3 -B bench_freeze_carry.py
```
