# Cobertura sintética de extração de campos de 32 bits

Experiência de 29 de dezembro de 2026. Apenas em memória, sem admissão para
treino, validação ou teste. A família histórica usa a etiqueta M68K e
numera o bit menos significativo como zero. O ensaio cobre a operação
matemática de extração sem sinal. Não executa instruções de um processador.

## Hipótese e método

Variar sistematicamente a largura e a posição pode aumentar a cobertura
efetiva com o mesmo limite de 500 casos. Existem 528 pares válidos
`(hi, lo)` com `0 <= lo <= hi < 32`. Para cada par, a chave inclui
o valor extraído e ignora os bits exteriores. Por exemplo, para os bits
7 a 4, 0xA1 e 0xAF representam ambos 10. Alterar apenas o bit 0
não acrescenta um caso.

O gerador percorre as larguras a partir das duas extremidades, alternando
posições baixas e altas. Cada primeira palavra deriva da etiqueta de origem,
da semente e do par de índices. Perante uma colisão, avança o valor no
campo até à primeira alternativa livre. Se todos os valores já ocorreram,
salta a posição e contabiliza a lacuna. A escolha depende do conjunto de
exclusões e pode introduzir viés. É adequada para medir cobertura técnica,
sem demonstrar representatividade estatística.

## Comparação com os bancos fixos

O mesmo verificador `measure` processou 500 linhas de referência do banco A
e 500 linhas candidatas por braço, com o mesmo executável C que lê um bit de
cada vez. O gerador excluiu as chaves de A e B antes de escolher o prefixo.
A comparação principal mantém A fixo. A verificação adicional usa A e B
como exclusões para os dois controlos sintéticos.

| Medida face a A | B original | Síntese com exclusões |
|---|---:|---:|
| Linhas candidatas | 500 | 500 |
| Linhas em colisão | 446 | 0 |
| Chaves exclusivas distintas | 30 | 500 |
| Pares de posição e largura exclusivos | 7 | 500 |
| Larguras distintas exclusivas | 1 | 32 |
| Posições iniciais distintas exclusivas | 7 | 32 |
| Divergências com C, incluindo a referência | 0/1 000 | 0/1 000 |

Face à união dos dois bancos, o controlo sintético sem exclusões teve
11 colisões em 500 casos. Com a mesma semente e limite, a seleção com
exclusões teve zero. Na passagem completa, 521 das 528 posições e larguras
tinham algum valor disponível. A referência C confirmou as 1 000 etiquetas
dos bancos e as 521 novas. O prefixo de 500 pertence a esse conjunto.
As repetições de verificação não acrescentam exemplos únicos.

## Reprodução sem dados privados

Executar no diretório deste módulo em ambiente isolado.

```sh
out=$(mktemp -d)
cc -std=c11 -O2 -Wall -Wextra -Werror legacy_field_reference.c -o "$out/field-check"
export LEGACY_FIELD_REFERENCE="$out/field-check"
python3 -B -m unittest -q test_field_independent test_legacy_field_coverage
python3 -B bench_legacy_field_coverage.py
```

Os testes usam apenas exemplos artificiais. Os bancos originais, a semente
local, as linhas geradas e as impressões digitais privadas permanecem locais.
Os resultados agregados acima exigem as fontes fixadas na auditoria local.
O ensaio regista também erros de cardinalidade, etiquetas inválidas e a
primeira divergência sem expor o operando. As verificações independentes
comparam a extração com cortes numa cadeia binária e com o executável C.

103 testes aprovados em cada um dos dois ambientes, 91 anteriores e 12 novos.

### Medição de tempo

A medição emparelhada no Windows foi interrompida pelos controlos de
recursos e prioridade interativa. A retoma não obteve reserva do worker.
Não há percentis válidos para os bancos locais.

Como controlo separado, `bench_legacy_field_coverage.py` compara em Linux
x86-64 isolado dois prefixos sintéticos de 500 linhas, ambos com a mesma
semente e as mesmas 528 referências artificiais. Python 3.12.16, GCC 14.2,
um aquecimento e 31 pares em ordem alternada. Cada medição inclui a
verificação, o processo C e a agregação. Não inclui a geração.

| Controlo sintético | Colisões | P50 em ms | P95 em ms |
|---|---:|---:|---:|
| Mudança de semente | 23 | 8,456 | 10,492 |
| Mesma semente com exclusões | 0 | 8,369 | 12,357 |

O P95 foi mais alto nesta amostra. Não há demonstração de aceleração.
Estas entradas são apenas testes de software, sem relação com a semente
local ou com a avaliação dos modelos.

## Limites e próxima verificação

A exclusão só abrange as famílias reconhecidas nas fontes fornecidas.
É necessário auditar exposições adicionais, equivalências entre gramáticas
e a linhagem das restantes fontes antes de congelar uma avaliação independente.
Sem treino, alteração da política ativa ou alegação de ganho de precisão
do NEO ou de latência do MORPHEUS.
