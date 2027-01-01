# MORPHEUS — qualificação nativa Windows da retoma JSON

24/12/2026, ensaio isolado com o lease autorizado adquirido. Windows AMD64,
Python 3.12.16, SQLite 3.55.0; sem inferência real, treino, promoção ou mudança
de produção. Verificação de blobs Git de todos os 32 ficheiros Python de cada
staging: referência `fcd2d8455864feeeafc2c2bde762b7e749177096`
mais os dois ficheiros de ensaio novos; candidata
`c1348a66713c74ad5ca655e15d64d3116c683e78`.

## Mesmo percurso, regressão

`python -B -m unittest discover -q`: 120 grupos em cada variante.
Referência: 15 subcasos ambíguos retomados indevidamente (falhas esperadas
do teste novo); candidata: 120/120 aprovados, 15/15 rejeições antes de
novo pedido, TEXT/BLOB legítimo preservado. Tempo unittest 9,395 → 7,391 s
(apenas uma execução, não uma conclusão de desempenho). Aviso ResourceWarning
de socket fechado na candidata observado; não é regressão de teste demonstrada
nem resolução do ciclo. Os casos são sintéticos de infraestrutura, não holdout.

`python -B bench_checkpoint_json_shape.py --baseline <probe_checkpoint.py pinado>`
executou 8 pares alternados, 100 amostras por variante e par, as mesmas
24 linhas legítimas, reabrir + begin. Medianas por par:

| µs | Referência | Candidata |
|---|---:|---:|
| P50 | 1820,00 | 1871,80 |
| P95 | 2004,35 | 2071,55 |

P50 +2,85%, P95 +3,35%: pequeno custo observado, não melhoria de latência.
Base de teste intacta (SHA-256), zero pedidos adicionais. O benefício
demonstrado é a segurança da retoma, não precisão de pesos, TTFT ou latência
interativa. Não foi realizado reboot, não foram testados checkpoints reais.
PR em rascunho; instalação e merge não efetuados.
