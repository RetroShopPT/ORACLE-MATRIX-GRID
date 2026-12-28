# NEO — validação incremental de journals de sobreposição

O verificador anterior revalida o prefixo inteiro após cada checkpoint.
Para 15 recibos, 60 000 linhas físicas e lotes de até 4096 linhas, a
referência visita 490 080 linhas. A experiência incremental preserva em
memória um prefixo validado e verifica apenas o novo recibo; no último
checkpoint verifica independentemente o journal completo. 120 000 visitas,
75,5% menos. A identidade do snapshot, os IDs, os pins e os limites são
preservados. A validação falhada ou cancelada não avança o estado.

O estado não é um checkpoint persistente. Após reinício, é obrigatório
revalidar o journal com tip independente, e reconstruir o estado usando
todos os recibos validados, sem confiar em estado serializado. O chamador
mantém o lease, confirma o pin por leitura independente e o scope. A
experiência não modifica o scanner, as fontes, a fila ou a política ativa;
não prova ausência de contaminação.

## Evidência sintética

`python -m unittest -q test_incremental_journal test_overlap_coverage test_overlap_journal test_resumable_overlap test_numeric_overlap test_numeric_overlap_reference`

51/51 testes, 9 novos, incluindo paridade de todos os prefixos, interrupção
atómica, corrupção/pins, regressão de conjuntos, fontes vazias e replay.
25 pares alternados: P50 36,681 → 8,885 ms, P95 38,716 → 12,355 ms no mesmo
percurso de validação em memória, com verificação integral final incluída.
A preparação de recibos, matching, E/S e inferência não são medidos.
Python 3.12 em ambiente isolado, não GRID. Ganho apenas neste
microbenchmark, sem promoção, treino, ganho de pesos ou versão nova.

Rollback: manter o verificador de prefixo completo, sem qualquer alteração
de formato ou estado persistente.
