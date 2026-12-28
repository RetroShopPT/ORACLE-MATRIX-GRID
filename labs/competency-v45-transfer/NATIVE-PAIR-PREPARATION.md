# Piloto nativo de apêndice e recuperação (28-12-2026)

O primeiro ensaio Windows com ambos os leases e guard real completou
apenas a referência, 17 460,578 ms e 234 chamadas guard no percurso
temporizado (seis recibos, âncora 4, apêndice 7, pin e nova recuperação).
A candidata foi interrompida pelo deadline existente, antes de publicar
o sétimo recibo. Não existe par nativo válido, speedup Windows, nem
autorização de implantação. O prefixo real não foi modificado.

A hipótese de continuação é preparar **somente os dados sintéticos**
fora da janela nativa, em ambiente isolado, com manifesto independente
de conteúdo e SHA-256. A execução nativa verifica o manifesto e todo o
inventário estável antes da primeira escrita, mantém o guard real e
ambos os leases e executa as duas recuperações integrais e o apêndice.
Nunca reutiliza diretórios com sufixos, pin errado, entradas adicionais,
ou trabalho interrompido. Não usar em dados reais. O manifesto não
protege contra um atacante que também controla a autoridade externa.

## Evidências independentes

Python 3.12.16, Linux x86_64 isolado: 125/125 testes, incluindo referência
C11 e quatro testes novos de preparação, duas ordens, divergência,
ausência, sufixo e interrupção. Uma primeira descoberta de testes
falhou por ausência local de carry_reference.c no staging; foi reposto
o ficheiro sintético de referência já existente e a suite completa passou.

21 pares alternados, 1 601 linhas sintéticas, 32 001 bytes; comparação do
mesmo percurso temporizado, mesmo pin, tip e sumário final em todos.
Chamadas guard totais (incluindo preparação durante execução) 719→554
(-22,95%), incluindo verificação do manifesto. Dentro dos braços
temporizados, permanecem 234 e 221 chamadas respetivamente (antes/depois
da preparação). P50 de duração do harness completo em x86_64:
30,639→25,092 ms, excluindo preparação offline no segundo percurso e
usando guard contador; não é comparação de custo total ou latência
real do sistema. Nenhuma inferência, treino ou teste de qualidade de
modelos. Não reduzir a frequência de guard nem alterar políticas.

Próximo passo: preparar num ambiente isolado, fixar manifesto
independentemente, transferir para novo staging (sem reutilizar o
piloto anterior), validar sob ambos os leases e guard reais.
Se a janela não comportar ambas as medições, registar adiamento e
não aumentar deadline ou promover a variante.
