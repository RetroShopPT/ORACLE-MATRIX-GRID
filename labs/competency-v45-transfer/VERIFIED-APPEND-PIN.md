# Apêndice experimental com leitura exata e pin (28-12-2026)

**Hipótese:** no percurso de continuação autorizado, a requalificação
estrutural integral adicional durante `capture_pin` repete trabalho já
executado pela referência integral imediatamente antes da publicação.
Podemos substituir apenas essa segunda repetição por leitura estável e
igualdade dos bytes com a cadeia integral verificada.

- Base: PR #74, commit `5e77ea450f63d16e84db62ab268fed8eff69ac6f`.
  `baseline_readback.py` é uma cópia byte a byte do qualificador deste commit,
  apenas para comparação reproduzível.
- Ambas as variantes recuperam o prefixo de seis recibos, com âncora
  agregada de quatro e dois pins externos; comparam referência integral
  com incremental; publicam o sétimo recibo, validam a autoridade,
  publicam o pin e recuperam novamente por replay completo.
- A candidata conserva inventário, limites, manifest, identidade de
  ficheiros/raízes, hashes, cadeia, autoridade, âncora e guard. A igualdade
  dos bytes só é usada dentro da operação que executa a referência integral
  antes da primeira escrita. Não aceita provas persistidas nem substitui
  a retoma independente. Se interrompida entre as duas publicações,
  a retoma rejeita o sufixo sem pin. Não se elimina nem adota esse sufixo.
- Sem autorização para produção. Continua necessária a aquisição dos
  leases existentes e validação de recursos, prioridade interativa e
  pausa. Não altera a cadência, os gates, os modelos, o treino ou clearance.

## Teste e medição

87/87 testes: regressões do journal/pins/âncora/identidade/integração
e nove novos testes de igualdade da publicação/restart, inconsistência
da referência/incremental, prefixo ausente, sufixo não autorizado, entrada
estranha, alteração de bytes, âncora incorreta, interrupção e autoridade.

```sh
python -m unittest -q test_verified_append_pin test_resume_directory test_checkpoint_pins test_aggregate_anchor test_windows_file_identity test_incremental_journal test_overlap_journal test_anchored_metadata_integration
python bench_verified_append_pin.py
```

21 pares alternados por execução, Python 3.12.16 x86_64, fonte sintética
25 601 linhas, 512 001 bytes; guards verificam seis ficheiros de pausa
reais (não existe atraso artificial). Inclui recuperação inicial,
comparação, publicações duráveis e recuperação final;
exclui geração do lote e preparação dos diretórios.

| Medida | Base | Candidata |
|---|---:|---:|
| P50 (ms) | 40,285 | 32,573 |
| P95 (ms) | 63,509 | 44,131 |
| Chamadas guard | 606 | 500 |

Medianas -19,1%; P95 -30,5%; chamadas guard -17,5%.
Sem divergências nos pins nem na recuperação integral final.
A primeira execução exploratória apresentou 39,208 vs 32,208 ms P50
e 46,663 vs 44,696 ms P95; a tabela usa a repetição após confirmação
dos módulos de referência no commit fixado.
Oscilação de P95, amostra pequena e execução x86_64 isolada.
Não representa Windows, NTFS real, GRID, latência do Morpheus,
precisão de modelo, aprendizagem de pesos ou aprovação de dados.
O próximo passo é medir no Windows, em staging, sob leases e guard
reais (com cópia independente e controlo de interrupções). Não substituir
o pipeline operacional sem demonstração de equivalência e ganho nativo.
