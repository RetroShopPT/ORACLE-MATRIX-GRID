# NEO68K / OLIE — qualificação IPL7 e regressões (22-12-2026)

Hipótese única: preservar o nível externo IPL7 no acknowledge
da referência Musashi, em vez de gerar uma transição artificial.
[Faithful PR #16](https://github.com/RetroShopPT/AmigaRecompKit/pull/16)
commit `9cacb5a633367b0dbe5b1417ece2c69ccf33561b`; reprodução, revisões e fonte na
documentação NEO68K-FAITHFUL-IPL7-REFERENCE.md.

Linux: 2240 cenários independentes, três fases por cenário,
mesmos estados e fonte, builds isoladas com INT_ACK=0 vs
INT_ACK=1 + callback explícito sem limpeza da linha. Ambas
as configurações preservam os outros flags e Moira fixado.
Baseline OFF reproduz o segundo frame indevido quando o
setter reaplica 7; ON conserva a linha até mudança externa.
O default_int_ack_callback também limpa a linha, portanto a flag
sozinha não é uma solução. Não modificar runtime Faithful ou XTREME.

| Fase | Baseline Musashi | Candidato Musashi | Moira |
|---|---:|---:|---:|
| Subida a IPL7 | 2240/2240 | 2240/2240 | 2240/2240 |
| IPL7 mantido, máscara 7 | 0/2240 | 2240/2240 | 2240/2240 |
| Descida amostrada + nova subida | 0/2240 | 2240/2240 | 2240/2240 |
| Estados de fase | 2240/6720 | 6720/6720 | 6720/6720 |

A falha no estado mantido propaga-se para a fase rearm;
não contar as 4480 falhas como eventos independentes.
Regra apenas por máscara: 4032/6720; regra edge+mask:
6720/6720 neste conjunto, não uma emulação completa.
ON: exatamente dois acknowledges de nível 7 nos 2240 cenários.
Regressões repetidas com callback explícito: IRQ 0..6
3584/3584, trace 1024/1024, MOVE.B 8192/8192 por referência.
A validação dos agregados não autentica a execução por si só.

`python -m unittest -v test_qualify_ipl7`: 12/12 Windows e Linux.
Apenas Linux executou C++ e os dois builds; testes Windows
qualificam os mesmos ficheiros (não são novos casos).
Não despachado pelo GRID. Mac sem margem de carga suficiente.

`python qualify_ipl7.py /path/to/isolated/results` em
oracle-fusion/evolution-lab/faithful-reference valida o baseline
negativo, candidato, contagem, sincronização e regressões.
Hashes verificados em ambos os nós:
- qualify_ipl7.py 0a5defa75cc7317914df9a5c2c21abacc8e774732abe093a01cde583d56e4907
- test_qualify_ipl7.py 1fb02cc204f90dc1a5cb932fd35a7b2d5bc39867c6d1ff92dfb2335963315f63
- matched-off-result.txt 49e8ba706a34aa26a0d8a802af5f71ee75f0db2efb04e7304205e96bc633e9f6
- on-result.txt eef389a3fccdc3dd246b49c8e1fe691fb2429956a4ae4b5f000738119656ddd5
- irq_boundary_witness-result.txt f73066a83f6358f165858d95e352e172815e7d7f5c17d04fe439fc20577b6f3e
- nop_trace_witness-result.txt cb75f795584922ee51e1711ab8bb9eea5d415ae9c7790c7a1652e2d33d8d8fe2
- move_byte_witness-result.txt 77837a457befdd19c66c5c217cdfd710282712a5147210dc62841aef4fa0f4ff

Limites: supervisor MC68000, T=0, NOP, prioridade anterior
mascarada, linha mantida e descida amostrada; sem pulsos
sub-instrução, timing, RTE, alteração da máscara em IPL7
mantido, trace+IRQ ou teste de runtime. A consulta Oracle
recuperou factos revistos sobre níveis 0..6, não respondeu
à pergunta sobre IPL7; não tratar como verdade nova.
Não inferência/treino de modelo, sem admissão de exemplos,
sem alteração de gates ou produção, sem promoção.
Próxima: trace+IRQ após esta qualificação ou regra IPL7
mantido com máscara reduzida; intercalar linhagem ARM64
pendente sem repetir candidato rejeitado.
