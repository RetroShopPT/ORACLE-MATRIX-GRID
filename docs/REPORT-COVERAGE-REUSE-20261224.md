# MORPHEUS — reutilização da referência congelada por comparação

Hipótese: a latência do comparador estrito pode ser reduzida sem relaxar a
integridade JSON nem a validação de cobertura. A revisão
`a0219f3e7c268fa72707aa374ecc8a5e5f4e5825` (PR #36) regenerava e calculava a
impressão digital da mesma suite duas vezes por comparação normal: uma
vez para cada relatório. Como identidade, parâmetros e seed têm de
coincidir, a referência pode ser regenerada uma só vez, **dentro da chamada**.

A implementação construída verifica o pin independente e partilha apenas
o mapa ID/domínio dessa suite. Continua a verificar cada relatório
separadamente: tipos da seed, seed igual à referência, pin, contagem,
identidade de cada caso, domínio, completude e consistência dos agregados.
Não há cache entre chamadas. Não altera JSON estrito, sessões, regras
de residência, scores, routing, treinos ou gates. A API pública
`validate_coverage` permanece disponível.

## Evidências

- 34 blobs Python da referência conferidos por hash Git.
- Teste de regressão: antes 2 chamadas de regeneração e 2 de fingerprint,
  depois 1 de cada. O teste falha na referência; os outros quatro novos
  grupos passam. Candidato final 127/127 grupos, incluindo rejeição dos
  40 documentos ambíguos da PR #36 e controlos válidos. Os cenários de
  residência, retoma, comparação histórica e cobertura mantêm-se.
- Ambiente isolado Linux x86_64, CPython 3.12.16; uma CPU, ordens
  baseline/candidato alternadas. Mesmas duas fixtures sintéticas de 24
  casos, mesmos ficheiros, pin, operação e interpretador. Cada passagem
  mede leitura, descodificação JSON estrita e comparação num processo
  residente (sem arranque Python). 6 000 pares, 12 000 saídas idênticas
  à referência.

| Passagem | P50 ref. → cand. (µs) | P95 ref. → cand. (µs) |
|---|---:|---:|
| 1 | 575,415 → 461,251 | 2008,099 → 1790,072 |
| 2 | 571,095 → 465,368 | 2524,560 → 2150,604 |
| 3 | 566,908 → 458,729 | 2256,540 → 1617,998 |

P50 entre -18,51% e -19,84%; P95 entre -10,86% e -28,30% neste percurso
restrito. A cauda do delta emparelhado permanece ruidosa (positiva).
Não extrapolar para outros sistemas.

Dois ensaios do benchmark CLI existente (inclui criação de processo,
entradas, cálculo, saída), 40 pares cada, 160 saídas idênticas:

| Passagem | P50 ref. → cand. (ms) | P95 ref. → cand. (ms) |
|---|---:|---:|
| 1 | 125,832 → 125,683 | 150,325 → 149,404 |
| 2 | 123,421 → 123,956 | 140,934 → 140,520 |

O ganho de núcleo não se traduz em ganho material CLI demonstrado.
Estas medições **não são latência de inferência ou Morpheus fim-a-fim**.

## Qualificação Windows, ainda incompleta

No teste nativo isolado das revisões originais da PR #36, o baseline
`c1348a66713c74ad5ca655e15d64d3116c683e78` aceitou os 40 documentos
sintéticos ambíguos. Foram verificadas todas as fontes Python do baseline
e candidato respetivamente (32 de 32, 34 de 34). A suite nativa do
candidato excedeu o limite de 50 segundos; não há resultado final
nem P95 nativo. O trabalho retomável subsequente não adquiriu a licença
de execução (lease). A comparação in-process acima usa o candidato
novo em ambiente independente, não a execução nativa interrompida.

Próximo passo: continuar em staging nativo sob lease autorizado,
com verificações de prioridade entre invocações, sem repetir o
baseline já verificado. Confirmar os testes direcionados e a mesma
comparação CLI antes de considerar qualquer instalação. Nenhum modelo
foi carregado, nenhum treino executado, nenhuma alteração em produção.

## Reproduzir

```sh
python -B -m unittest discover -q
python -B bench_shared_coverage_manifest.py --baseline /path/to/previous/compare_reports.py --pairs 2000
python -B bench_report_json_ingress.py --baseline /path/to/previous/compare_reports.py --pairs 40
```

O baseline dos dois benchmarks é o comparador **já estrito** da revisão
indicada. As dependências restantes são idênticas. O benchmark não usa
relatórios reais ou dados de treino/avaliação privados.

## Retoma nativa Windows — 24 de dezembro, 08h UTC

Em staging isolado, com lease existente adquirido e gates de pausa,
prioridade interativa e recursos verificados entre invocações, foram
novamente conferidos **34/34 blobs da referência estrita**
`a0219f3e7c268fa72707aa374ecc8a5e5f4e5825` e **36/36 blobs do candidato**
`32a3f3d39c214a9293cfae43480d1a902cd6a3b1`. Não foi repetida a suite
integral interrompida. Os grupos direcionados `test_shared_coverage_manifest`,
`test_frozen_coverage`, `test_report_json_ingress` e
`test_comparison_contract` passaram **18/18** em 10,538 s (unittest).

O mesmo benchmark de leitura, JSON estrito e comparação in-process,
com as duas fixtures sintéticas e ordenação alternada, produziu 600
saídas idênticas em 300 pares; as contagens de regeneração/fingerprint
foram 2/2 na referência e 1/1 no candidato.

| Métrica | Referência (µs) | Candidato (µs) | Variação |
|---|---:|---:|---:|
| P50 | 1693,50 | 1438,35 | -15,07% |
| P95 | 1859,70 | 1560,10 | -16,11% |

Delta emparelhado P50 -238,55 µs e P95 -158,20 µs. A execução do
benchmark demorou 1,358 s; a sessão isolada (verificações, staging e
ensaios) 13,481 s. A segunda aquisição destinada ao benchmark CLI foi
recusada pelo lock existente; zero pares CLI foram realizados no Windows.
O ganho é do comparador em processo residente, não do caminho CLI,
TTFT ou latência fim-a-fim do Morpheus. A suite integral permanece
validada apenas no ambiente independente anterior (127/127 grupos).
Nenhum treino, alteração de pesos, instalação, alteração de política ou
promoção resultou deste ensaio. Retomar CLI apenas numa janela elegível;
seguir o backlog de hipóteses independentes e não repetir o lote nativo
já concluído.
