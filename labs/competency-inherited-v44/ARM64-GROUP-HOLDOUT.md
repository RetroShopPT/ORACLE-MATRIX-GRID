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

## Verificação do histórico anterior

`arm64_history_window.extend_history` compara a janela de referência com
uma janela mais longa que termina na mesma execução. A entrada inclui
o recibo anterior, os blocos ARM64 dos bancos originais, as impressões
dos bancos, a revisão, a prática e a referência independente. A origem
destes elementos e a correspondência entre cada número de execução e
os bytes do relatório devem ser verificadas pelo chamador.

O leitor exige relatórios consecutivos. Rejeita chaves JSON duplicadas,
identificadores de âmbito malformados, relatórios repetidos mesmo que a
formatação mude, blocos desalinhados e alterações aos relatórios relevantes
da janela de referência. Distingue a repetição de um lote em execuções
diferentes da repetição do mesmo relatório. Valida a identidade do lote
e da divisão antes de incluir um relatório ARM64 do âmbito selecionado.
O resumo inclui a impressão da lista ordenada de números e hashes dos
relatórios lidos. Uma lacuna invalida a janela solicitada.

A referência tem de reproduzir o resultado anterior. A comparação exige
as mesmas chaves por divisão e a mesma geometria em ambas as janelas.
Uma contagem maior indica que se observou mais histórico. Não altera
o que o modelo aprendeu. Um relatório de uma tentativa rejeitada também
pode documentar uma avaliação. A confirmação da linhagem dos pesos
requer evidência independente.

### Falha reproduzida

Com um iterador de uma só passagem por divisão, a validação consumia as
linhas antes da projeção. O teste `Window.test_one_shot` contabilizava
zero dos dez grupos de teste observados. A correção materializa uma
divisão de cada vez e recupera os dez. O cálculo anterior com listas
mantém o resultado.

### Ensaio integral com dados sintéticos

Este ensaio usa dois bancos artificiais e uma referência C. As linhas de
outras famílias funcionam apenas como marcadores. As posições dos
relatórios e as coincidências foram escolhidas para testar a contagem.

| Medida | Últimos 300 relatórios | Todos os 5 210 relatórios sintéticos |
| --- | ---: | ---: |
| Lotes ARM64 selecionados | 10 | 200 |
| Grupos de treino observados | 40 | 800 |
| Grupos de teste originais já observados em treino | 1 | 25 |
| Grupos exclusivos de teste originais já observados em avaliação | 4 | 75 |
| Grupos de teste candidatos observados em treino ou avaliação | 0 | 0 |

As impressões de treino, validação e teste permaneceram iguais em cada
braço. A ausência de coincidências no candidato é esperada porque o
gerador já excluía os dois bancos completos. A ampliação do histórico
real fica por verificar. Não houve treino ou medição do modelo.

Com as variáveis da secção de reprodução definidas, executar

```sh
python3 -B -m unittest -v test_arm64_history_window
```

A bateria completa passou de 118 para 126 testes em Linux x86-64 com
Python 3.12.16 e GCC 14.2.0. Todos passaram. A comparação desta extensão
no ambiente de destino permanece pendente.

## Conflito entre classificação e lote ARM64

Na revisão `079412743eb654b8f8ad91a4a44c3f4f41e9da09`, o leitor
descartava um relatório antes de comparar o lote se o domínio ou o
âmbito parecesse alheio ao diagnóstico. No exemplo de dois lotes do
teste `Window`, mudar apenas o domínio do primeiro para C reduzia de
20 para 10 a contagem de grupos exclusivos de teste já observados em
avaliação. O leitor indicava dois relatórios percorridos.

Agora o leitor cruza a impressão completa declarada pelos relatórios
excluídos com todos os blocos ARM64 fornecidos pelo chamador. Reutiliza
as impressões já confirmadas e calcula as dos restantes blocos uma vez.
Se houver conflito, rejeita a comparação e identifica a primeira execução
em conflito. Não decide qual dos campos estava errado. Um índice de bloco
coincidente com um lote diferente continua a ser insuficiente para rejeitar
um relatório. Uma impressão declarada e não nula tem de ter 64 dígitos
hexadecimais. Sem impressão, com valor nulo ou com o conteúdo e a
classificação ambos adulterados, esta verificação não prova ausência de
exposição. Continua a ser preciso verificar a origem dos ficheiros.

### Comparação sintética em Linux x86-64

O teste `Window.test_cross_domain_pairs` usa dois blocos, quatro domínios
e três âmbitos. Para cada combinação há um conflito e um controlo com
impressão diferente. Os resultados na mesma bateria foram os seguintes.

| Medida | Referência | Candidato |
| --- | ---: | ---: |
| Conflitos detetados | 0/24 | 24/24 |
| Controlos excluídos corretamente da contagem | 24/24 | 24/24 |
| Lotes selecionados na janela válida de 5 210 relatórios | 200 | 200 |
| Mediana da janela sintética completa, 10 repetições | 275,7 ms | 272,1 ms |

Para reproduzir, usar os comandos de compilação anteriores, mantendo
`v42-independent/projection42.py` na pasta irmã para a bateria completa.
Em duas cópias isoladas, usar o mesmo `test_arm64_history_window.py`
desta revisão com os módulos da referência e do candidato. Executar
`python3 -B -m unittest -v test_arm64_history_window.Window.test_cross_domain_pairs`.
Na referência, os 24 subcasos falham por ausência de rejeição.

Para medir a janela, executar em quatro processos pela ordem referência,
candidato, candidato, referência, na pasta da cópia correspondente.

```sh
python3 -B - <<'PY'
from time import perf_counter
from test_arm64_history_window import synthetic_window, digest
before, clean = synthetic_window()
for _ in range(5):
    start = perf_counter()
    a, b = synthetic_window(foreign_hashes=True)
    elapsed = (perf_counter() - start) * 1000
    assert a == before and b["paired"] == clean["paired"]
    print(round(elapsed, 2), digest((a, b)))
PY
```

Os 20 resultados com impressões externas tiveram o mesmo SHA-256
`678dd25ff0d93f528319ee741fe1819aa41201c7b4360bbe8ff102e649fed7e7`.
A medição inclui a geração dos dados, a leitura e a referência C. A
dispersão não permite concluir que haja aceleração. A bateria original
passou em 158 testes e a revista em 166. A correção é experimental.
Não se demonstrou um conflito no histórico real, melhoria de precisão
do modelo, redução da latência de resposta ou admissão de dados.
