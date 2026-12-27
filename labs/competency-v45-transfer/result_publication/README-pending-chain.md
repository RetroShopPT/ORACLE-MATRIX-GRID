# Verificação de continuidade de recibos pendentes (experimental)

Base: PR #57, commit `2c078d66c551bec40420c314c574d7b0ec5cd917`.

## Hipótese

Verificar apenas a impressão digital do recibo mais recente e o seu
predecessor não deteta alterações, perdas ou reordenações anteriores.
Antes de reconciliar uma lacuna de fontes, verificar **todos** os
recibos pendentes, sem os confundir com relatórios de horas observadas.

`verify_pending_window` recebe bytes imutáveis ordenados, intervalo
UTC fechado inclusivo e SHA-256 dos dois extremos conservados previamente
pelo chamador. Verifica contagem/horas contíguas, pins, cada ligação
imediata, JSON sem chaves repetidas ou números não finitos, marcadores
explícitos de não observação/pendência e contrato do conjunto de métricas
(todas nulas). Nulo não significa zero. Os limites são 168 horas,
2 MiB por recibo, 32 MiB no total. Erros sanitizados; nenhum acesso a
ficheiros, rede, publicação ou execução de tarefas.

Compatibilidade explícita para um primeiro recibo legado sem schema
e sem métricas/identificador de hora, se os marcadores de pendência
forem válidos e o seu hash previamente pinado; nunca mais de um.
Possibilidade separada de aceitar um link sem hora declarada, desde
que o predecessor corresponda ao hash e à sequência validada. Estes
casos são contados no resultado, nunca apresentados como validação do
contrato ausente. As referências a paths e cópias aninhadas do histórico
não são seguidas. Nenhum dado omitido é reconstruído ou imputado.

Não é um mecanismo de autenticação contra um produtor que possa
alterar os pins, nem uma prova de verdade dos dados. Os pins têm de
vir de evidência previamente conservada; o chamador é responsável
pela leitura segura e pela origem da evidência. Integridade de
recibos pendentes não prova execução, métricas ou aprendizagem.
Não alterar ficheiros de horas existentes nem criar outra rotina.

## Benchmark sintético

Linux x86_64/Python 3.12.16 independente, não nó GRID. Os 24 ficheiros
parentais da experiência foram verificados contra o commit da PR #57;
um artefacto histórico local não fez parte da publicação.

Referência: testemunho deliberadamente limitado ao SHA-256 do último
recibo e à ligação hash ao predecessor imediato (não uma alegação de
comportamento do coordenador em produção). Baseline medida antes de
escrever o candidato, 7 rondas. Mesma fixture de 16 recibos, 63 alterações
(16 mutações, 16 eliminações, 16 inserções duplicadas e 15 trocas
adjacentes), pins dos extremos fixos. Ambas as verificações aceitam o
caso válido; referência rejeita apenas 7/63, candidato 63/63.

| Casos | Último link | Cadeia completa |
|---|---:|---:|
| Mutações | 2/16 | 16/16 |
| Eliminações | 2/16 | 16/16 |
| Inserções duplicadas | 1/16 | 16/16 |
| Trocas | 2/15 | 15/15 |
| P50 / P95 por validação (ms) | 0,004046 / 0,012838 | 0,245551 / 0,345891 |

21 rondas alternadas, 100 verificações por ronda, fixture em memória;
quantil P95 nearest rank. O custo adicional medido de P50 é ~0,242 ms
por janela de 16 recibos, não melhoria de latência. Aumenta a cobertura
de validação. 110/110 testes aprovados (99 herdados e 11 novos).
Testes incluem passagem de meia-noite, campos nulos vs zero,
metadados inconsistentes mesmo com hashes recalculados, compatibilidade
legada explícita, limites e ausência de leitura de paths.

## Reprodução

```sh
python -B -m unittest discover -v
python -B bench_pending_chain.py --rounds 21
```

A fixture é original e sintética, não material de treino. Esta
experiência não reconstrói relatórios, não valida NTFS ou serviços
reais, não altera os scanners ou gates existentes e não avalia modelos.
Rollback: não usar o novo módulo ou regressar à revisão pai.
