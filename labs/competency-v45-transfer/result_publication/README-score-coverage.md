# Cobertura conjunta explícita de contagens de avaliação (experimental)

Base: PR #54, commit `51ff9f7688de90355021d3c3c08582c267d425be`.
Hipótese única: a validação de coerência por relatório não basta para
interpretar somas horárias quando os campos conhecidos vêm de relatórios
diferentes. Os agregados antigos perdem informação de cobertura conjunta.

## Contraexemplo e solução

Considere dois relatórios de um mesmo split:

- A: (total=10, baseline=3, candidato=4, regressões=1); B: desconhecido.
- A': (total=10, baseline=3); B': (candidato=4, regressões=1).

Os quatro totais antigos são idênticos nos dois cenários. No primeiro
há um relatório com quatro contagens conjuntamente observadas, no
segundo não há nenhum. A validade aritmética dos valores observados
não permite inferir os restantes. Uma divisão das somas antigas
não constitui uma precisão emparelhada.

A opção **experimental**, por defeito desligada,
`include_score_coverage=True` acrescenta `score_coverage` a cada hora
no scanner partilhado e no de hora única. Para cada split independente:

- `reports_by_mask`: contagem de relatórios por máscara de presença
  (ordem total, baseline, candidate, regressions; 1=inteiro conhecido,
  0=ausente/nulo). Zero conhecido mantém presença; nenhum relatório não
  é o mesmo que um relatório sem campos.
- `complete_reports`: número de relatórios com máscara 1111.
- `complete_report_sums`: as quatro somas restritas a essa mesma
  população de relatórios; null se não existir qualquer tuplo completo.
- `all_reports_complete`: verdadeiro apenas se existe pelo menos um
  relatório e todos possuem os quatro campos.

As somas completas não constituem identidade nem comparabilidade de
holdout, modelo ou domínio; podem incluir avaliações repetidas ou
heterogéneas. Não inferir taxas de precisão, promoção, ganho de pesos,
ou existência de avaliações independentes. As somas antigas são
conservadas apenas para compatibilidade. Estado adicional limitado a
16 máscaras e quatro acumuladores por split/hora. Sem novas leituras,
sem alteração de relatórios, gates, publicação ou agendamento.
Mantém-se rejeição fail-closed das contagens impossíveis da PR #54.

## Resultados

Linux x86_64/Python 3.12.16 independente (não nó GRID).
Benchmark de 256 pares ordenados de máscaras de presença (16×16),
dois splits e dois percursos de scan: 1024 verificações de cobertura,
não exercícios de treino. A referência produz 110 ocorrências em que
a mesma assinatura de somas já observada corresponde a cobertura
conjunta diferente da primeira ocorrência dessa assinatura. O candidato
retém as somas, mas disponibiliza informação de cobertura em todas.

| Métrica sintética | Referência | Candidato opt-in |
|---|---:|---:|
| Cobertura conjunta exata | 0/1024 | 1024/1024 |
| Hora única, membros exatos/ronda | 64/64 | 64/64 |
| Seis horas, membros exatos/ronda | 384/384 | 384/384 |
| Hora única P50/P95 (ms) | 111,919 / 251,345 | 118,950 / 224,350 |
| Seis horas P50/P95 (ms) | 142,613 / 208,431 | 146,173 / 201,307 |

Baseline anterior à edição: sete rondas. Comparação posterior: 21
rondas alternadas, a mesma árvore read-only com 1024 relatórios
sintéticos, a preparação fora da janela medida. Campos antigos
inteiramente iguais em todas as rondas, e somas completas verificadas
contra todos os campos conhecidos da fixture. P95 nearest rank.
P50 aumentou 6,3%/2,5%; não se afirma ganho de velocidade.
90/90 testes (82 parentais, oito novos).

## Reprodução e limites

```sh
python -m unittest discover -v
python bench_score_coverage.py --baseline-dir /path/to/pinned-parent --rounds 21
```

O benchmark verifica os dois blobs Git de referência antes de os
executar. A fixture e os casos de validação são exclusivamente
sintéticos; não usar para treino. Este ensaio não valida o esquema
dos produtores históricos reais, NTFS, ARM64, execução no GRID, nem
precisão ou latência de inferência. Antes de integração: validar a
cobertura real por produtor, granularidade do modelo, domínio,
escopo e hash de holdout, duplicação/linhagem, e comparar pelo
mesmo percurso no Windows sob lease. Rejeitar comparação sem
evidência de identidade; não converter desconhecido em zero.
Rollback: omitir a opção ou usar a revisão base. Não fundir,
promover, reconstruir horas reais ou alterar produção automaticamente.
