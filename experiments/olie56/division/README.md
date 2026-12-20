# OLIE 5.6 — divisão de palavra no Morpheus

O adaptador Oracle reconhece perguntas explícitas sobre overflow de DIVU.W e DIVS.W no 68000 e calcula a divisão de operandos indicados como padrões de bits sem sinal. SRC tem 16 bits e DST tem 32. Em DIVS os bits são interpretados em complemento para dois. Entradas ambíguas, divisão por zero, larguras diferentes e pedidos compostos seguem o percurso anterior.

Exemplos aceites

- No 68000, como ficam as flags do CCR em caso de overflow na DIVU.W?
- M68K DIVS.W src=0xFFFD dst=7

Fonte técnica — [Motorola M68000 Family Programmer’s Reference Manual](https://www.nxp.com/docs/en/reference-manual/M68000PM.pdf), DIVS e DIVU. No overflow com divisor não nulo, X é preservado, V fica a 1, C a 0 e o destino mantém-se. N e Z são indefinidos. Os testes comparam os bits definidos, incluindo X.

## Instalação opcional

Usar uma pasta de preparação no mesmo nível que oracle_routing_v1, na instalação Windows validada da versão 5.6. Com o Python do projeto, correr test_div.py e differential.py. O segundo usa os executáveis locais da experiência 5.5 e a proteção de recursos da 5.3. Verificar o SHA256 do bridge.py revisto e passá-lo como argumento de install.py. O instalador guarda bridge.pre-div-word antes de alterar o encaminhamento. Colocar OLIE_DIV_OFF na pasta do módulo para desativar. Para restaurar o ficheiro anterior, executar install.py rollback. A restauração recusa alterações concorrentes e mantém a cópia e o módulo inativo.

## Validação de 20 de dezembro de 2026

Quatro testes unitários, cinco verificações do adaptador e 2552 vetores por motor (Moira, Faithful original e candidato) sem diferenças nos campos definidos. Primeiro exemplo, pedido sintético pelo mesmo cliente MCP no Windows, medido do início do processo até à saída. Uma observação por configuração. Antes, 36219 ms com resposta incompleta sobre as flags. Depois, 1006 ms com a regra completa. Segundo exemplo, 412 ms, quociente -2 e resto 1. Sem medição de latência móvel ou inferência geral. Sem alteração dos pesos.

Próximo passo — verificar a mesma cobertura na interface Web do Morpheus e medir uma série de pedidos independentes antes de alargar a gramática.