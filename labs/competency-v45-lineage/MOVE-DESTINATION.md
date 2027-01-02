# MOVE.W e destino da escrita

No MC68000, MOVE.W D1,D0 altera a metade baixa de D0. SWAP D0, MOVE.W D1,D0 e SWAP D0, por esta ordem, substituem a metade alta pela palavra baixa de D1 e conservam a metade baixa de D0. Com D0=0x1234ABCD e D1=0xFEDC8001, os resultados são 0x12348001 e 0x8001ABCD. Se todas as palavras forem iguais, o resultado por si só não distingue as duas sequências. Esta equivalência de dados exclui o CCR.

## Ensaio

Em cada par, os operandos são os mesmos. Só muda a sequência. Compare
a previsão direta do registo com a seleção entre BFI com deslocamento 0
e BFI com deslocamento 16. Repita a escolha com a ordem trocada. A primeira
e a segunda consulta têm de indicar a mesma operação correta. Um par
exige as duas sequências certas nas duas ordens. Escolher sempre o mesmo
deslocamento resolve 12 de 24 casos, mas zero dos 12 pares.

Use `cases(excluded)` com os operandos conhecidos dos lotes de tradução,
prática e painel anterior. O gerador exclui cada palavra de 16 bits em
qualquer posição e rejeita conjuntos insuficientes. Congele a sequência
gerada por hash antes da inferência. A ordem dos destinos alterna entre
pares. Os mesmos componentes de instrução podem ter aparecido no treino.
A exposição no pré-treino é desconhecida. Não admitir o painel ao treino.

Use `requests` com o mesmo adaptador, geração determinista, limite de 16
tokens e grupos de quatro. Distribua as seis permutações das três consultas
pelos seis grupos. Registe (D0, D1, deslocamento esperado, resposta decimal,
opção, opção invertida). Descodifique com `paired_move.unsigned(text,32)` e
`parse`. Respostas inválidas ficam como None. `evaluate` mede os erros sem
os corrigir. Somar as latências das duas escolhas para a comparação por
grupo. A escolha seguida de inserção é um procedimento assistido.

## Verificação

Execute `python -B -m unittest discover`. Para testar a sequência longa,
compile `move_destination_refs.cpp` como em [MOVE-WORD.md](MOVE-WORD.md)
e exija código de saída zero e 65 536 linhas. Em cada instrução comparam-se
D0, PC e SR nos dois emuladores. No fim verifica-se também D1. A referência
independente concatena os dois bytes inferiores de D1 e de D0. A comparação
não inclui barramento, temporização ou execução de um binário ARM64.

No ensaio MC68000, Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`
e Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824` concordaram nos
65 536 casos. Usaram-se objetos existentes verificados por hash. O LLVM
produziu `203c0033` e `203c1033` para as duas instruções BFI em ordem
de bytes little-endian. Este teste de montagem não mede desempenho.

Exercício fora da avaliação — use D0=0x5555AAAA e D1=0x0000FFFF.
Explique por que se obtêm 0x5555FFFF e 0xFFFFAAAA.

[Manual Motorola, SWAP](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=289)
e [BFI em A64](https://www.scs.stanford.edu/~zyedidia/arm64/bfi_bfm.html).

