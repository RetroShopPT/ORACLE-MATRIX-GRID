# NEO · Verificação de respostas de prática M68K e ARM64

Uma projeção identifica a pergunta e os operandos relevantes. Uma
resposta errada pode conservar exatamente essa projeção. O SHA-256 de
um ficheiro também pode coincidir se o erro já existia na revisão inicial.

## Âmbito do ensaio

A função opcional `checked_practice_snapshot` verifica as duas séries
de prática de 30 linhas cada, pela ordem M68K e ARM64. Cada série contém
dez operações com entradas de 8, 16 e 32 bits. A resposta é o valor
sem sinal de 32 bits no registo de destino. O tamanho da entrada não
muda a largura da operação. Por exemplo, com D0 igual a 255 e D1 igual
a 1, ADD.L produz 256. Devolver zero por limitar o resultado a oito
bits seria um erro. Esta pergunta também é distinta do transporte em ADD.B.

Usar apenas ficheiros técnicos locais autorizados e manifestos fixados
numa revisão independente. Passar os conteúdos originais em bytes e os
resumos SHA-256 hexadecimais em dois dicionários com as chaves `m68k`
e `arm64`. Os outros dois argumentos seguem [o formato das projeções](PINNED-SOURCES.md).

```python
snapshot = checked_practice_snapshot(raw, streams, pins, digests)
```

A função verifica o formato, a ordem, a largura e o resultado de cada
operação. Rejeita campos duplicados, operações desconhecidas, linhas
em falta e diferenças entre os operandos lidos e as projeções fixadas.
O resultado é uma cópia das projeções para consumo exclusivamente local
como `additional_sources` de `diagnose_pinned_exposure`. Não o publicar.
Perante erro, interromper o ensaio e preservar os originais. A verificação
dos ficheiros brutos abrange apenas a prática. As outras quatro origens
mantêm a verificação de projeções. Não há admissão automática nem escrita.

## Comparação de 30 de dezembro de 2026

Referência em `b8f7a6d6ea2223a65bd4f52d844c2372b63a6ed4`.
Dois lotes sintéticos originais com os mesmos operandos por arquitetura.
Em cada uma de 60 variantes, inverteu-se o bit menos significativo de
uma resposta antes de calcular o resumo do ficheiro. As projeções
permaneceram intactas. O controlo é um único par de lotes sem alterações.

| Medida | Apenas projeções | Com verificação das respostas |
|---|---:|---:|
| Respostas incorretas detetadas em M68K | 0/30 | 30/30 |
| Respostas incorretas detetadas em ARM64 | 0/30 | 30/30 |
| Linhas intactas preservadas | 60/60 | 60/60 |
| P50 por par de lotes (ms) | 0,072 | 0,273 |
| P95 (ms) | 0,164 | 0,509 |
| P99 (ms) | 0,237 | 0,997 |

O percurso anterior só verificava as projeções. A nova leitura e
verificação acrescentaram custo. Medição em Python 3.12.16, fora do
GRID, com duas rondas de aquecimento e 100 pares alternados em memória.
A preparação dos dados e a referência C ficaram fora da cronometragem.

O teste diferencial com uma referência C independente, bit a bit,
verificou 6 810 combinações distintas de operação e operandos sem
divergências. Por operação usou 169 combinações de fronteira e 512
pares pseudoaleatórios. Passaram os 214 testes anteriores e oito novos.
Para reproduzir os testes específicos com Python e um compilador C11
neste diretório, executar

```sh
python3 -B -m unittest test_practice_rows
python3 -B bench_practice_rows.py
```

A comparação cobre apenas o valor de destino. Não valida flags, execução
nativa, recompilação, aprendizagem do modelo ou latência do MORPHEUS.
Não foram avaliados lotes reais. A integração depende da verificação
da origem e do projetor local, da separação dos conjuntos e de uma
reserva válida. A reversão consiste em retirar a chamada experimental.
Nenhum percurso ativo foi alterado.
