# Qualificação experimental: readback de dependências antes de avançar o cursor

A PR #77 recebe hashes de readback já verificados; não lê artefactos. A PR #69
valida um plano e retoma a escrita de um sufixo. Este adaptador de **leitura
exclusiva** liga os dois contratos: exige plano/prior com pins independentes,
plano canónico, cadeia integral, prefixo contíguo (incluindo feedback e
auditoria, antes da primeira hora), identidade/bytes e segunda leitura.
Rejeita conflito, órfão, mudança ou afirmação de receipt sem readback. Não
publica nada nem concede autorização de lease. O chamador continua responsável
pela posse, pins e recursos. Não substitui a retoma #69.

## Medição comparável

Fixture sintética original do teste de replay (#69), quatro horas e seis
artefactos; 64 máscaras de presença possíveis (7 prefixos legais e 57
estados inválidos). Mesmo percurso de inspeção sem escrita, mesmas respostas
esperadas. A referência **diagnóstica**, não um driver de produção, verifica
apenas os ficheiros horários e invoca o cursor #77. Não prova os dois
antecedentes. Exemplo: ficheiro da primeira hora correto mas sem feedback
e auditoria; não se pode avançar o cursor.

| Métrica | Diagnóstico | Adaptador |
|---|---:|---:|
| Classificação correta | 51/64 | 64/64 |
| Aceitações inválidas | 13 | 0 |
| Rejeições inválidas | 0 | 0 |
| P50 / P95 do lote (ms) | 10,840 / 20,617 | 42,413 / 54,305 |

15 rondas alternadas. As 64 árvores são as mesmas para cada braço e seus
bytes/identidade/mtime permanecem inalterados. Python 3.12.16, Linux x86_64
isolado, não um nó GRID; custo adicional de validação, não aceleração.
34 testes aprovados (9 novos, 11 de replay, 14 de cursor, incluindo
interrupção, mutação, conflito, pins, idempotência e links); separadamente
49 testes dos módulos de scan/guard/cursor. Os novos testes exigem
preservação de fonte, falha fechada quando a evidência não é suficiente e
reconciliação de publicação que antecedeu receipt. O teste de mutação
injeta uma escrita externa num fixture temporário e confirma rejeição.
Sem alegação de garantia contra escritores hostis ou perda súbita de
energia; o lease e armazenamento confiável continuam pré-requisitos.

```sh
python -B -m unittest -q test_hourly_prefix_readback test_hourly_batch_replay test_hourly_pending_prefix
python -B bench_hourly_prefix_readback.py
```

Não houve fecho histórico, inferência, admissão de dados ou ganho de pesos.
O adaptador não foi executado no Windows nativo. Próximo passo: qualificar o
mesmo percurso com um plano #69 já validado sob os leases existentes; não
construir autorizações a partir do plano, nem omitir horas não publicadas.
Nenhum merge, instalação ativa, alteração de gates ou versão. Para rollback
experimental basta manter o pai e não importar este módulo.
