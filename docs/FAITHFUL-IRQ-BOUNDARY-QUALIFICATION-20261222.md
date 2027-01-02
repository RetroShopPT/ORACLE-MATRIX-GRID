# Qualificação IRQ conjunta NEO68K / OLIE

22-12-2026. Hipótese isolada: divergências de IRQ ao comparar
retorno de APIs com fronteiras arquiteturais distintas.
[Faithful PR #16](https://github.com/RetroShopPT/AmigaRecompKit/pull/16),
commit `77b099357c6fcd7bcbe4c2f2b354968f392a5036`. Não é defeito de emulação nem alteração de runtime.

| Mesmos casos | Retorno bruto Musashi | Fronteira qualificada | Moira |
|---|---:|---:|---:|
| IPL 0..6 mascarado/ausente | 2240/2240 | 2240/2240 | 2240/2240 |
| IRQ elegível | 0/1344 | 1344/1344 | 1344/1344 |
| Total | 2240/3584 | 3584/3584 | 3584/3584 |

Cada IRQ elegível tinha o frame correto, mas o retorno já tinha
executado MOVEQ no handler. O primeiro instruction hook observa
o frame e estado antes da instrução. Sincronizar a amostragem
da linha IPL; verificar tanto o hook como o estado pós-instrução.
Revisões e comandos na PR #16. Limita-se ao MC68000 supervisor,
T=0, IPL 0..6 e autovetor. NMI/nível 7, trace+IRQ ou timing
não demonstrados. O snapshot anterior recuperou um facto de
trace sem IRQ; não respondeu à questão, logo resposta incompleta,
sem avaliação de pesos.

3584 estados novos de avaliação; 1024 NOP trace e 8192
MOVE.B são regressões repetidas, aprovadas por referência.
A validação dos três ficheiros de contagens e 10/10 testes
Python por nó Windows/Linux/Mac não é nova execução C++ nem
novo job expedido pelo GRID. Execução diferencial só Linux.
Não admissão a treino, nenhum peso modificado ou modelo promovido.

Testes independentes de qualificação: `python3 -m unittest -q test_qualify_irq`;
`python3 qualify_irq.py /path/to/isolated/results` verifica
contagens/negativo e regressões, não autentica o stdout.
Gerar irq-result.txt, nop_trace_witness-result.txt e
move_byte_witness-result.txt com os witnesses da PR #16
(códigos saída 0). Hashes:
- irq-result: f73066a83f6358f165858d95e352e172815e7d7f5c17d04fe439fc20577b6f3e
- nop_trace: cb75f795584922ee51e1711ab8bb9eea5d415ae9c7790c7a1652e2d33d8d8fe2
- move_byte: 77837a457befdd19c66c5c217cdfd710282712a5147210dc62841aef4fa0f4ff
- qualify_irq.py: f979a185ab58edc77bb3f194d00ed13b3ff4ac619396069960e8a23883cea0ed
- test_qualify_irq.py: c58724a70a8a9628ec9566d28c34006310b1b52f8c07872a8002593c9b299c1a

Aprendizagem técnica: comparar PC guardado, PC do handler,
máscara ativa e SR guardado separadamente; não confundir
diferença de granularidade da API com erro arquitetural.
Próxima hipótese M68K: IPL7 edge/NMI separada ou trace+IRQ
após qualificação de polling. Intercalar auditoria independente
de candidato ARM64, sem repetir answer-only rejeitado.
