# Qualificação nativa do adaptador SenseNova — 2026-12-24

Experiência isolada sobre o candidato `ef2cf64306d1d1a4ebd637bbe995355a81f92890`, PR #42. Uma RTX 4000 (8 GiB), Q4 + projetor visual F16, execução CUDA SM75. O modelo não foi alterado.

## Percurso emparelhado

Cada fixture sintética de três retângulos percorreu o mesmo `dispatch`: flag desativada (scan determinístico), depois flag experimental ativada e runner nativo com lease real. O scan de pixels confirma a resposta de forma independente. O processo nativo termina entre casos. A verificação de recursos e do lease foi repetida antes de cada caso. Nenhuma imagem privada, ação externa ou fila de treino foi usada.

| Fixture | Esperado | Determinístico (ms) | Nativo total (ms) | Processo nativo (ms) | Pico VRAM amostrado (MiB) | Seleção nativa |
|---|---|---:|---:|---:|---:|---|
| red-left | left | 19.374 | 6535.072 | 5880.764 | 4456 | sim |
| red-middle | middle | 18.371 | 6319.793 | 5708.615 | 4426 | sim |
| red-right | right | 18.526 | 6286.000 | 5639.521 | 4409 | sim |

- 3/3 corretos em ambos os percursos, 3/3 seleções nativas aceites pelo contrato, 3/3 leases concluídos.
- P50 total: 18.526 ms determinístico e 6319.793 ms nativo (cerca de 341x mais lento). P95 por nearest-rank (apenas máximo de três amostras): 19.374 e 6535.072 ms, não uma estimativa estável de cauda.
- Confiança emitida: 0.999681–0.999742; não calibrada neste conjunto. Não é uma taxa de precisão.
- Antes de cada execução: VRAM livre 7100 MiB, RAM disponível superior a 21 GiB, GPU 0–1%, temperatura 42.2–45.7 C. Pico amostrado total, não VRAM incremental atribuível exclusivamente ao modelo.
- Regressões offline no Windows: 15/15, 0 erros/falhas (`unittest discover` no módulo de staging). Flag de produção continuou desativada e marcador de inferência ausente após conclusão.

## Decisão

Ganhos demonstrados: passagem da seleção nativa de não executada a 3/3 casos autorizados e recuperação do lease nos mesmos casos. **Não** houve ganho de precisão face ao scan ou melhoria de latência. O smoke anterior de localização oficial (IoU 0.969793) é uma evidência separada, não um holdout de visão independente. A flag permanece desativada: não é racional substituir o scan em casos com referência determinística de 19 ms. Não é disponibilização automática no GRID; não houve despacho por scheduler, promoção, treino, merge ou reinício.

Próximo passo: validar um conjunto visual independente, público/sintético, que requeira uma capacidade não coberta pelo scan, com avaliação congelada, baseline determinístico apropriado (OCR/Playwright), negativos e repetições controladas; medir carregamento, P50/P95 e recuperação. Preservar os gates e o fallback. Se não houver benefício, manter o especialista experimental e avançar para OpenFrogNano conforme a prioridade aprovada.
