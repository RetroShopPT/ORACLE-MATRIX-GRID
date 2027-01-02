# NEO · Auditoria de UBFIZ em registos W

O objetivo é detetar exercícios equivalentes entre subconjuntos já definidos.
O verificador não cria partições, não altera dados e não autoriza avaliação ou treino.

## O que identifica um exercício

Segundo a [referência da Arm](https://support.arm.com/documentation/100076/0100/A64-Instruction-Set-Reference/A64-General-Instructions/UBFIZ),
UBFIZ coloca os bits menos significativos da origem na posição indicada e
preenche o resto com zeros. Para uma pergunta que pede apenas o valor sem
sinal do destino W, a chave guarda a operação, a posição, a largura e o
valor dos bits copiados. A chave não descreve a execução de um bloco completo.

Com posição 4 e largura 8, as origens 3 e 259 produzem 48 pelo mesmo cálculo.
A origem 6 com posição 3 e largura 8 também produz 48, mas testa outro
deslocamento. Em BFI os bits de destino fora do campo são preservados.
Para a variante de prática com posição zero, só reconhecemos a equivalência
quando esses bits já são todos zero e a resposta confere. Por exemplo,
inserir 3 nos oito bits baixos de 256 com BFI dá 259. UBFIZ daria 3.

## Reprodução com dados sintéticos

Na pasta deste laboratório, com Python 3 e um compilador C11, executar

```sh
work=$(mktemp -d) || exit 1
trap 'rm -f "$work/ref" && rmdir "$work"' EXIT
cc -std=c11 -O2 -Wall -Wextra -Werror arm64_ubfiz_reference.c -o "$work/ref"
ARM64_UBFIZ_REFERENCE="$work/ref" python3 -B -m unittest test_arm64_ubfiz
```

O teste cobre as 528 combinações válidas de posição e largura, com seis
padrões por combinação. A referência em C copia um bit de cada vez.
O teste de sete linhas passa os mesmos dados pelos dois critérios.
A comparação literal encontra 0 das 4 linhas de teste nos subconjuntos
anteriores. A projeção encontra 3 linhas, correspondentes a 2 chaves.
Uma chave de teste fica exclusiva. A contagem por linha inclui repetições.

## Âmbito da medição de 29 de dezembro de 2026

Nos dois bancos fixos, a análise experimental reconheceu 1 000 casos
UBFIZ entre 20 000 enunciados ARM64. O analisador anterior reconhecia zero.
Todas as 1 000 respostas coincidiram com a referência em C. Os operandos
literais eram distintos, mas só havia 913 chaves efetivas. Em cada banco
8 de 50 casos de teste coincidiram com treino. Na união, 13 de 100 linhas
de validação e 16 de 100 de teste coincidiram com treino. Restam 84 chaves
de teste sem coincidência nesta verificação limitada.

A função `audit` recebe as linhas ARM64, o analisador anterior, uma função
de referência independente e, opcionalmente, as linhas de prática.
Os campos `exact` e `effective` usam a mesma população verificada.
Uma resposta nativa inválida ou divergência na referência interrompe a análise.
Linhas de outras famílias sem suporte continuam desconhecidas. São necessários
o histórico de exposição, a verificação das outras famílias e um banco
independente antes de medir aprendizagem. Nenhum exemplo de avaliação é
exportado pelo diagnóstico.
