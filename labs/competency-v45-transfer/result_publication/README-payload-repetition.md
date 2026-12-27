# Repetição de fingerprints de relatórios (auditoria experimental)

Base: PR #56, commit `f97c9293a338872a018cd6a82c98abd0f39f3fb4`.

## Hipótese única

A reconstrução por diretório conta dois report.json com bytes iguais como
dois registos. Por exemplo, copiar três vezes um relatório com 80
apresentações e 40 atualizações aumenta as somas, mas não demonstra
quatro treinos independentes. O scanner já conserva SHA-256 por registo;
o agregado legado não explicita a população de fingerprints repetidos.
Não se deve deduplicar automaticamente: sem identidade do produtor,
dois jobs distintos podem produzir bytes iguais; uma repetição lógica
pode ter bytes diferentes (timestamp, metadados ou serialização).

A opção `include_payload_repetition=True` no scanner de uma/seis horas
(ou até 24 horas) acrescenta apenas um diagnóstico local por hora:

- número de registos, fingerprints distintos, grupos repetidos, registos
  nesses grupos e ocorrências adicionais (n-1 por fingerprint).
- número de ocorrências adicionais com valor conhecido e soma, para
  apresentações e updates; idem número de valores true para as três
  flags. Nulo significa ausência de valor conhecido, não zero.
- nenhum hash/nome individual acrescentado pelo diagnóstico. Os dados
  antigos, incluindo os SHA-256 já presentes nos registos, não mudam.

A chave é SHA-256 dos bytes originais lidos/validados, não o hash da
divisão dos dados. A hipótese criptográfica de igualdade de fingerprint
não é uma prova de identidade de execução. Os subtotais de ocorrências
adicionais não são uma dedução autorizada das contagens antigas,
uma medida de trabalho perdido ou uma contagem de jobs/treinos únicos.
Não agrupar por score, domínio nem representação JSON normalizada.
Não alterar ficheiros, publicar horas reais, admitir dados, alterar
gates ou agendamento. Memória O(n), com n limitado pelo máximo de
entradas da leitura existente; nenhuma leitura adicional.

## Resultados

Linux x86_64 independente, Python 3.12.16; não nó GRID. 20 ficheiros
parentais da experiência (incluindo os dois módulos editados) verificados
em GitHub; um artefacto local de referência histórica não é parte desta
publicação. Fixtures exclusivamente sintéticas/disjuntas de treino.

256 atribuições de quatro payloads a quatro diretórios, em dois
percursos (hora única e batch), 512 diagnósticos. Referência independente
agrupa bytes originais, não os hashes fornecidos pelo scanner.

| Métrica sintética | Referência explícita existente | Candidato opt-in |
|---|---:|---:|
| Diagnóstico completo disponível e exato | 0/512 | 512/512 |
| Percursos com repetição assinalada | 0/464 | 464/464 |
| Falsos positivos nos 48 percursos sem repetição | 0 | 0 |
| Hora única P50/P95 (ms) | 88,284 / 127,364 | 89,676 / 108,674 |
| Seis horas P50/P95 (ms) | 99,961 / 114,251 | 87,498 / 119,486 |

A referência já inclui hashes que permitem calcular a repetição; os 0
significam ausência do novo diagnóstico explícito, não incapacidade
matemática de identificar hashes iguais. 21 rondas alternadas em 1024
relatórios (64 por hora selecionada, 16 fingerprints, 48 ocorrências
adicionais), 1 e 6 horas. Resultados legados e score_coverage inteiramente
iguais; 64 e 384 membros exatos por ronda. Fixture preparada fora da
janela medida. P95 nearest rank. Baseline antes da edição (7 rondas)
P50/P95 de 98,093/117,455 e 119,500/142,015 ms. Latências variáveis e
P95 de seis horas piorou; **nenhum ganho de velocidade afirmado**.
99/99 testes Python (90 herdados e 9 novos). Cobre contagens desconhecidas
vs zero, flags, payload semanticamente igual mas bytes diferentes,
hash de batch igual com payload diferente, escopo horário, resultados
legados, guardas de invalidez e opção estritamente booleana.

## Reprodução e reversão

```sh
python -B -m unittest discover -v
python -B bench_payload_repetition.py --baseline-dir /path/to/pinned-parent --rounds 21
```

O benchmark verifica os dois blobs parentais antes de executar a sua
referência. Rollback: omitir a opção ou voltar ao commit pai. Não
implantar sem medir o esquema do produtor real e confirmar identidades
de job, lease, NTFS, cobertura e recuperação. Não comprova ganhos de
modelo, treino, despacho GRID ou latência Morpheus.
