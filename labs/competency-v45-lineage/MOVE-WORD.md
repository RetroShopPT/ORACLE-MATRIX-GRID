# v45 — localizar erros em MOVE.W D1,D0

A avaliação anterior comparava o resultado final de 32 bits. Se o resultado estivesse errado, faltava distinguir a metade que o destino conserva da metade que recebe da origem. O diagnóstico devolve as duas falhas quando ambas ocorrem. Não atribui uma causa interna ao modelo a partir da resposta.

Em MOVE.W D1,D0 no MC68000, D0 conserva os 16 bits superiores e recebe os 16 bits inferiores de D1. Para D0=0x1234ABCD e D1=0xFEDC8001, o resultado é 0x12348001. Comparar as duas metades separa falhas de preservação e de inserção. BFI W0,W1,#0,#16 e BFXIL W0,W1,#0,#16 produziram a mesma codificação no ensaio LLVM. Esta comparação de dados exclui o CCR.

## Reprodução

Na pasta deste laboratório, executar `python -B -m unittest -q`. Para a verificação diferencial, compilar `move_word_refs.cpp` como C++20 com os cabeçalhos e a biblioteca de Moira e os objetos de CPU, operações e softfloat de Musashi. Usar revisões compatíveis com o laboratório anterior, Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd` e Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824`. Encaminhar a saída de texto do executável para `python -B move_word.py` e confirmar também o código de saída do produtor. Os objetos locais existentes foram usados com hashes verificados. Não se demonstrou uma compilação reproduzível das dependências.

O programa compara D0, D1, SR e PC após uma instrução. O leitor confirma a ordem dos casos, o valor de D0 e os cinco bits do CCR. Cada metade relevante percorre os 65 536 valores uma vez, sem cobrir todas as combinações possíveis. Para cada resultado, invertem-se em separado os bits 0 e 16 e depois ambos. O ensaio de montagem usa `clang++ --target=aarch64-none-elf -c compare.s -o words.o`, com as duas formas indicadas em linhas consecutivas na secção .text.

## Independência

O controlo por pares deteta um resultado já exposto, mesmo quando mudam bits descartados. A função `screen` distingue combinações de metades anteriormente vistas e reutilizações de apenas uma metade, por função do operando. A função `panel` constrói seis grupos de quatro controlos. A variação de cada bit de sinal é independente. A falta de grupos suficientes interrompe o ensaio. Estes controlos correlacionados são de diagnóstico e ficam excluídos do treino. A exposição no modelo base é desconhecida.

Referências técnicas — [Motorola M68000PRM, MOVE](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=220) e [A64 BFXIL](https://www.scs.stanford.edu/~zyedidia/arm64/bfxil_bfm.html).

## Resultado reproduzido

Os dois emuladores concordaram nos 65 536 estados. A comparação de igualdade já detetava as 196 608 alterações artificiais. O novo diagnóstico localizou corretamente as 196 608, sem divergências no conjunto original. O ganho é a localização do erro. A montagem produziu a mesma sequência de quatro bytes `20 3C 00 33` para cada forma. Não houve execução nativa ARM64 nem avaliação de pesos. A suíte local passou de 26 para 34 testes, todos aprovados também em modo otimizado.

Um exercício de diagnóstico é comparar `0x00008001` e `0x12340001` com o resultado do exemplo acima. No primeiro caso perdeu-se a parte superior de D0. No segundo perdeu-se o bit de sinal da palavra de D1. Estes exemplos não fazem parte de um treino ou de uma avaliação independente.
