# Reconstrução de uma hora fechada pelo instante do relatório (experimental)

## Hipótese verificada

O percurso de referência de auditoria seleciona os diretórios cujo
report.json tem mtime no intervalo [início - 5 min, fim + 5 min),
só depois interpretando observed_at. Uma cópia/restauração ou edição
posterior pode mudar mtime sem mudar o instante registado. O resultado
pode omitir relatórios pertencentes à hora sem qualquer erro relatado.
O PR #50 protege a publicação após interrupção, mas não corrige seleção.

O candidato scan_hour percorre todos os relatórios imediatos de uma
árvore confiável e estável; seleciona apenas pelo instante registado
normalizado em UTC, no intervalo semiaberto [início, fim). O hash e o
conteúdo interpretado provêm dos mesmos bytes. Limites explícitos de
entradas (20 000), bytes por relatório (4 MiB) e total lido (512 MiB);
a leitura de um relatório nunca usa mtime para decidir pertinência.
Timestamp inválido ou sem timezone, JSON ambíguo, erro de leitura,
link/reparse point, alteração detetada ou limite excedido interrompe
sem devolver métricas parciais. Diretórios sem relatório são contados
como não concluídos; não se presume ausência de trabalho.

## Medição de referência e candidato

Código de referência parametrizado a partir do percurso de seleção e
agregação anterior, incluindo a dupla leitura e o pré-filtro mtime.
O benchmark gera 512 relatórios sintéticos por cenário, quatro
diretórios sem relatório e um ficheiro não relacionado. 48 relatórios
pertencem à hora pela construção da fixture; 464 não pertencem,
incluindo relatórios com mtime dentro da janela. Nos dois cenários o
manifesto dos 48 pares nome/hash esperado é idêntico. No cenário
restaurado, 16 mtimes dos 48 são posteriores e 16 anteriores à janela;
os bytes, os instantes e os restantes mtimes não mudam. Python 3.12.16,
Linux x86-64 independente, sem GPU, rede, modelos ou nó GRID. 21 rondas
por cenário/arm, ordem alternada, cache de ficheiros quente; P95 por
nearest rank; latência de seleção + agregação, não publicação nem
inferência. Resultado final em bench-membership-final.json.

| Métrica | Referência | Candidato |
|---|---:|---:|
| Normal: pares nome/hash corretos | 48/48 | 48/48 |
| Pós-restauro: pares nome/hash corretos | 16/48 | 48/48 |
| Pós-restauro: apresentações contabilizadas (esperado 3840) | 1280 | 3840 |
| Pós-restauro: optimizer updates contabilizados (esperado 1920) | 640 | 1920 |
| Pós-restauro: omissões silenciosas | 32 | 0 |
| Normal: P50/P95 (ms) | 17,872 / 24,531 | 50,346 / 116,378 |
| Pós-restauro: P50/P95 (ms) | 14,249 / 21,191 | 48,138 / 81,187 |

Sem falsos membros nem hashes errados em ambos os braços. Os contadores
sintéticos não são treino; não constituem prova de aprendizagem.
O candidato lê 248 831 bytes de 512 relatórios por ronda e identifica
os quatro diretórios sem relatório. A escolha de ler todos os relatórios
é deliberadamente mais dispendiosa; não alegamos speedup.

48/48 testes aprovados: 23 novos e 25 regressões byte-idênticas do
PR #50 incluindo PR #46. Entre os novos: fronteira fim exclusiva,
offsets, epoch numérico junto à fronteira submicrossegundo, ordem
determinística, hash do mesmo payload, relatórios com bytes idênticos
em diretórios distintos, JSON inválido mesmo com mtime antigo,
timestamps/contadores inválidos, limites, links, mutação observada e
diretório inexistente. Inicialmente a execução agregada não importou
um módulo auxiliar de benchmark do pai; copiámos o módulo original
sem alterações, validámos os cinco blobs do pai e repetimos toda a
bateria. Nenhum teste final falhou ou foi ignorado neste ambiente.

Reprodução no diretório result_publication:

    python -m unittest -v test_hourly_membership test_hourly_bundle test_publication
    python bench_hourly_membership.py --baseline
    python bench_hourly_membership.py

## Integração e limites

- Não instala nem modifica o driver de auditoria, o coordenador, as
  cadências, os gates, os modelos ou as filas. Só código/testes
  isolados; não escreve resultados de treino ou histórico real.
- Em staging, confirmar o lease e a estabilidade da árvore, verificar
  tamanho e número de relatórios, schema real e compatibilidade NTFS.
  Substituir apenas o passo de seleção/contagem numa cópia do driver.
  Um ScanError deve bloquear a publicação, não ser transformado
  em contadores zero. Registar o número de diretórios sem relatório,
  o âmbito e a hora real de reconstrução, os limites e a completude
  do scan separadamente da completude histórica.
- Os metadados de ficheiro servem para detetar mutação durante a leitura,
  não para determinar a hora. A verificação é best-effort, não snapshot
  global, proteção contra um escritor hostil ou prova de durabilidade.
  A árvore e ancestrais têm de ser confiáveis e quiescentes.
- Não deduplica treino por conteúdo nem certifica que o timestamp
  declarado é verdadeiro. Nem prova que existem todos os relatórios
  históricos. Não recalcula histórico já publicado; em caso de conflito,
  conservar artefactos e auditar. As filas e os recursos lidos depois
  não são snapshots retroativos. O comparador de scores continua a
  descrever splits internos não necessariamente comparáveis.
- O próximo passo é medir no Windows, em árvore isolada e com schema
  real autorizado, a leitura e publicação via plano imutável do PR #50.
  Só considerar a sua aplicação após testes e backup; preservar o
  percurso de referência para rollback. Se a alteração de estratégia
  operacional exigir autorização, solicitá-la antes de aplicar.
