# NEO · Separação de grupos UBFIZ em ARM64

Uma pergunta com texto novo pode repetir um cálculo já visto. A auditoria
usa a [chave efetiva](ARM64-UBFIZ.md) para o valor final de W1. Distingue
uma coincidência com o banco de treino de uma coincidência com um lote
documentado num relatório. Nenhuma delas determina, por si só, a linhagem
dos pesos.

## Ensaio emparelhado

A experiência conserva as linhas de treino e a ordem das partições.
Para cada posição de validação ou teste, conserva a posição e a largura
do campo e os bits não utilizados da origem. Reserva novos bits baixos
com uma sequência determinística de passo ímpar no espaço do campo.
Exclui os grupos do banco inteiro, do histórico verificado, da prática
equivalente reconhecida e das linhas já geradas. Se o espaço se esgotar,
o ensaio falha. Os dados candidatos existem apenas em memória.

O chamador deve verificar os bytes e a revisão do banco, selecionar o
bloco ordenado da geração e do índice corretos e usar `verified_batch`
antes de `compare`. O verificador confere as impressões digitais do lote
e das suas divisões, a revisão, a contagem de apresentações e a ausência
de repetição de prática. O chamador deve verificar lacunas e duplicados
nos relatórios. As contagens de exposição são de grupos distintos.

## Resultado de diagnóstico de 29 de dezembro de 2026

Em 300 relatórios consecutivos, 10 corresponderam ao âmbito ARM64
selecionado. Os lotes identificaram 40 grupos UBFIZ de treino, cinco de
validação e cinco de teste. Quatro dos 84 grupos de teste exclusivos
do banco inicial já constavam de avaliações documentadas.

| Medida no mesmo percurso | Original | Candidato |
| --- | ---: | ---: |
| Linhas de treino, validação e teste | 800 / 100 / 100 | 800 / 100 / 100 |
| Linhas de validação equivalentes ao treino | 13 | 0 |
| Linhas de teste equivalentes ao treino | 16 | 0 |
| Grupos distintos de validação | 97 | 100 |
| Grupos de teste exclusivos face a treino e validação | 84 | 100 |
| Grupos de teste no treino observado | 2 | 0 |
| Grupos de teste na avaliação observada | 5 | 0 |
| Resultados confirmados pela referência C | 1 000 | 1 000 |

As impressões dos grupos de treino e da geometria mantiveram-se.
A referência C foi executada em x86-64. O âmbito exclui 19 000 linhas
de outras famílias e 27 casos de prática sem projeção. O histórico é
limitado e a origem completa dos pesos continua por confirmar. A mudança
dos operandos impede usar estes dois conjuntos para comparar a precisão
de modelos. É preciso congelar um único conjunto aprovado para ambos.
Não houve treino, admissão, inferência nem alteração de políticas.

## Reprodução sintética

Na pasta deste laboratório, com Python 3 e um compilador C11, executar

```sh
set -e
work=$(mktemp -d)
for src in *reference.c
do
    cc -std=c11 -O2 -Wall -Wextra -Werror "$src" -o "$work/${src%.c}"
done
export LEGACY_CARRY_REFERENCE="$work/legacy_carry_reference"
export LEGACY_FIELD_REFERENCE="$work/legacy_field_reference"
export LEGACY_MERGE_REFERENCE="$work/legacy_merge_reference"
export ARM64_UBFIZ_REFERENCE="$work/arm64_ubfiz_reference"
python3 -B -m unittest discover
python3 -B - <<'PY'
from test_arm64_ubfiz import row, witness
from arm64_group_holdout import compare
import json
rows = [row(i, i % 12 + 1, 8, "train" if i < 800 else
            "validation" if i < 900 else "test") for i in range(1000)]
batch = {s: [r for r in rows if r["split"] == s][:n]
         for s, n in (("train", 80), ("validation", 10), ("test", 10))}
d = compare(rows, [batch], [], 42, witness)
print(json.dumps(d, sort_keys=True))
PY
```

Este exemplo usa um lote fictício já dividido. As 1 000 origens diferentes
produzem 768 grupos efetivos. As 100 linhas de teste repetem treino na
referência e zero repetem treino no candidato. A bateria inclui falhas de
capacidade, marcas de lote alteradas e divergências da referência C.
