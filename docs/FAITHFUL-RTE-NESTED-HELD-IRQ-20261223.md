# NEO68K Faithful — qualificação de IRQ mantida em dois RTE (23/12/2026)

Hipótese única: o retorno com IRQ ainda ativa exige distinguir
acknowledge do dispositivo de desativação da linha, antes de atribuir
a divergência à CPU. Evidência experimental: [AmigaRecompKit PR #17](https://github.com/RetroShopPT/AmigaRecompKit/pull/17),
commit `f0e6683c3491f4c2f518b07b414d73b44bed618f`, `docs/NEO68K-FAITHFUL-RTE-NESTED-HELD-IRQ-REFERENCE.md`.

- 5376 casos sintéticos distintos (IPL 1–6, não IPL7); mesma entrada
  para os seis modos, sem dados de treino/holdout existentes.
- Moira 5376/5376 em cada reentrada. Musashi com IACK desativado
  ou callback default: primeira 5376/5376, segunda 0/5376; a linha
  é limpa internamente. A mera ativação de INT_ACK não resolve.
- Callback de autovector que mantém a linha: segunda reentrada
  5376/5376, 10752 callbacks e 10752 reescritas completas de frame;
  TRACE ON qualifica o percurso completo 5376/5376, zero estados
  desconhecidos. TRACE OFF é controlo negativo (2688 T=1 sem trace).
- Preflight independente 5376 casos, 10752 rejeições de unwind e
  crescimento indevido. 9 regressões históricas com saída idêntica.
- Linux staging CPU: seis processos de 0,29–0,33 s, RSS 9376–9564 KiB.
  Execução direta, não despacho GRID; sem inferência/treino.
- Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824`;
  Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`.
  Witness SHA256 `f4f6729239140f9cf8f6e9b95bc71b00d674634a8f39cd67ff37a3e4cde4a730`.
  Resultado held-ON SHA256 `7bbd0a1e3008f70227b4b35473a1d5d5bce9fc86a066d80b9c29f0b27698c653`.

Esta evidência evita um falso diagnóstico diferencial; não demonstra
melhoria de pesos, TTFT, desempenho de produção nem correção da entrada
trace+IRQ, de IPL7 ou do hardware físico. Runtime Faithful e XTREME
inalterados. Modelo candidato não avaliado neste ciclo por gate de
recursos; nunca repetir treino answer-only. Sem alteração de política,
promoção, integração de executor ou novos coordenadores. Próxima
prioridade: retomar comparação Llama quando elegível; no Faithful,
requalificar entrada trace+IRQ com IACK explicitamente controlado.
