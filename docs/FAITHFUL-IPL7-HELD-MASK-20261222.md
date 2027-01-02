# GRID / Oracle — MC68000 IPL7 com máscara baixada

Ensaio conjunto, 22/12/2026, AmigaRecompKit draft PR #16,
commit a614d3a80931a8ef00e34744aeda87549a738698. [Witness e documentação](https://github.com/RetroShopPT/AmigaRecompKit/blob/a614d3a80931a8ef00e34744aeda87549a738698/docs/NEO68K-FAITHFUL-IPL7-HELD-MASK-REFERENCE.md).

A hipótese é independente da anterior (linha a 7 com máscara 7 e
rearmamento por novo flanco). Uma instrução ANDI a SR real no handler
reduz a máscara mantendo IPL7; a segunda IRQ pode ser tomada sem
nova transição. O modelo de flanco apenas falha 3136 casos. O build
Musashi INT_ACK=0 limpa a linha internamente, por isso falha os mesmos
3136; o build INT_ACK=1, com callback autovetor que não a limpa, concorda
com Moira no frame e estado qualificado, 3584/3584 em vez de 448/3584.

Amostra de regressão: 2240 cenários IPL7 anteriores (6720 fases),
3584 IRQ 0..6, 1024 NOP trace, 8192 MOVE.B repetidos; todos aprovados.
12/12 grupos do validador em Windows e Linux. Output do C++ Linux OFF
SHA256 fefbb8e3a28e5add5bdb9f4b48cc353e200d47aaddcf165292a86f0ac40318ea,
ON a55c67d5d00612283ec7bcd2c2788a04cf3b68de5fb43a12026432405ef6cad7.
Windows verificou hashes e agregados, não compilou o C++ desta hipótese.
Execução direta isolada com leases existentes; não atribuir ao GRID scheduler.

`labs/faithful-held-mask/qualify_held_mask.py` verifica os agregados
esperados, modos e exit codes, cobertura, sincronização, ACK e grupos
mascarados. Não é executor de trabalho, não muda gates operacionais.

A causa verificada é do contrato/configuração da referência, não um
ganho de pesos, nem uma correção demonstrada do runtime. O pedido de
remediação M68K v42_project_traces continua pendente de avaliação
independente do modelo, sem admitir os casos ao treino. Os dados
de avaliação permanecem separados. Não houve mudanças ao coordenador,
routing, modelo de produção, currículo ativo ou versões.
Próxima hipótese Faithful: trace+IRQ ou RTE, distinta desta.
