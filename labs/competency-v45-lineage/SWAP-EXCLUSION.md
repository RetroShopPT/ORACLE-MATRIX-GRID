# Verificação de pares SWAP em V45

A instrução troca as duas palavras de 16 bits do registo. Aplicá-la duas vezes
recupera o valor inicial. Por exemplo, 1 produz 65 536 e 65 536 produz 1.
O par inverso é uma tarefa distinta, mas expõe os mesmos dois valores. Em
avaliações conservadoras convém reservar o par inteiro. Ver o
[manual M68000, SWAP](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=289).
O âmbito limita-se ao valor de D0 e exclui o CCR.

A função `audit_swap(direct, split, sources)` recebe duas sequências de
operandos na mesma ordem e fontes nomeadas com linhas V45. Compara o menor
valor entre x e SWAP(x). Recusa repetições, pares recíprocos internos,
palavras iguais, booleanos, rótulos inválidos e listas desalinhadas.
Nos menus, a exposição do operando fica separada de uma resposta numérica.
Uma colisão requer revisão. A ausência de colisões só vale para as fontes
fornecidas. O chamador verifica os hashes das fontes e a cobertura dos lotes.

## Reprodução

Na pasta deste documento, executar `python -B -m unittest discover` e
`python -B bench_swap_exclusion.py`. Para a referência independente usar
`cc -std=c11 -O2 -Wall -Wextra -Werror swap_reference.c -o verify` e enviar
um inteiro decimal sem sinal de 32 bits por linha pela entrada padrão.
A referência permuta cada bit separadamente.

| Grupo sintético | Chave anterior | Agrupamento por par |
|---|---:|---:|
| Mesmo operando | 4096/4096 | 4096/4096 |
| Inverso | 0/4096 | 4096/4096 |
| Controlos assinalados indevidamente | 0/4096 | 0/4096 |

Os testes medem cobertura de exclusão. Não avaliam pesos, desempenho ARM64,
aprendizagem ou memorização. Não há integração no treino ou na política ativa.
Para retirar o ensaio basta deixar de importar o módulo experimental.
