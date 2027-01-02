# EXT.W D0 no MC68000 — estado do registo e CCR

O ensaio anterior avaliava a palavra baixa pedida. Esse resultado é insuficiente
para validar a escrita no registo durante uma recompilação. Esta extensão
opcional compara os 32 bits de D0 e os cinco indicadores do CCR. Preserva a
pontuação anterior e não altera o runtime, o currículo ou o encaminhamento.

A instrução copia o bit 7 para os bits 8 a 15. Conserva a metade superior
de D0 e o indicador X. N e Z dependem da palavra resultante. V e C ficam a
zero. Ver [Motorola M68000PRM, página 4-106](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=210).

Exercício de diagnóstico com D0 igual a `0x12340080` e CCR inicial `0x10`.
O resultado é `0x1234FF80` com CCR `0x18`. Escrever `0xFFFFFF80` no destino
passa a comparação da palavra e destrói os bits superiores. Para o byte
zero, Z fica ativo mesmo quando a metade superior tem bits a um.
A primeira diferença segue a ordem palavra, metade superior, X, N, Z, V, C.
Essa ordem não indica qual foi a primeira operação executada incorretamente.

## Prova diferencial

Usámos as bibliotecas locais existentes. As revisões dos repositórios
associados eram [Musashi](https://github.com/kstenerud/Musashi/commit/313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd) e [Moira](https://github.com/dirkwhoffmann/Moira/commit/990e3d574a12bfed5d8c8a7868ca9afb371a2824). A auditoria local regista
os hashes dos objetos usados. A compilação deste ensaio não reconstruiu
as bibliotecas de raiz.

Cada referência executou uma instrução após reset sobre um pequeno mapa
sintético de memória. O teste verifica a transição do PC e a concordância
de D0 e SR. A saída, por ordem fixa, é comparada em Python com uma terceira
referência baseada em conversão de bytes com sinal. Uma divergência entre
referências ou um conjunto incompleto interrompe a avaliação.

| Ensaio | Palavra baixa | D0 e CCR |
|---|---:|---:|
| Estados válidos aceites | 16 384 | 16 384 |
| Alterações isoladas detetadas | 16 384 | 114 688 |
| Alterações fora da palavra que passam despercebidas | 98 304 | 0 |

Foram usados 256 bytes, duas partes superiores e 32 valores do CCR inicial.
Para cada estado alterámos separadamente um bit da palavra, um bit da
metade superior e cada um dos cinco indicadores. Estes erros são
deliberados. A prova mede a cobertura do verificador para estas alterações.
Não mede erros reais do modelo, ciclos de CPU ou desempenho de um backend.

## Reprodução

Usar um ambiente isolado, Python 3.12 e objetos compatíveis com o compilador
e as opções das respetivas configurações. A compilação de referência usou
Clang em Windows. As variáveis abaixo apontam para as dependências locais.
O diretório MOIRA contém Moira.h. MUSASHI contém m68k.h e os objetos.

```sh
set -e
clang++ -std=c++20 -O1 -I "$MUSASHI" -I "$MOIRA" ext_state_refs.cpp \
  "$MOIRA_LIB" "$MUSASHI/m68kcpu.o" "$MUSASHI/m68kops.o" \
  "$MUSASHI/softfloat/softfloat.o" -o ext_refs
./ext_refs > states.txt
python -B bench_ext_state.py < states.txt
python -B -m unittest -q
python -BO -m unittest -q
```

Os testes unitários sem as bibliotecas usam apenas os vetores calculados
em Python. Todos estes vetores ficam fora de treino e de avaliação de
aprendizagem independente. O ensaio não autoriza promoção.
