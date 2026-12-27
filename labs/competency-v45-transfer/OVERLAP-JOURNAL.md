# Experimental: validação da cadeia de checkpoints de sobreposição

O restauro de #67 recebe o último checkpoint e um tip independente. Sem
verificar os predecessores, não distingue um journal completo de um prefixo
ausente/reordenado/corrompido, mesmo quando o tip final continua válido.
Também não verifica a contagem cumulativa contra linhas físicas do snapshot.
O complemento é opt-in, só leitura, sem alterar a semântica de rastreio.

Exige um tip confiável, snapshot pinado e cadeia completa por ordem. Verifica
schema, identidade, ligação, flags, progresso, orçamento de batch, contagem
de linhas não vazias e monotonia dos conjuntos. O guard cooperativo é
consultado por lote e a cada 256 linhas. Não procura ficheiros, não altera
checkpoint, treino, gates, locks, produção ou modelos. Não recalcula matches
semânticos, não certifica disjunção do holdout nem autoriza uso no treino.
Tip confiável e snapshot continuam pré-condições; os hashes não substituem
proveniência. Não constitui sandbox para input hostil.

## Validação isolada

- 1 journal íntegro preservado; 7 anomalias (prefixo ausente, lacuna, ordem,
  repetição, corrupção, contagem e regressão de conjuntos) recusadas 7/7,
  face a 0/7 no restauro isolado anterior.
- 30/30 testes no subconjunto de sobreposição, incluindo oito novos.
- 120 pares alternados, métricas no JSON. O percurso de referência é a
  validação/restauro do último checkpoint (inclui construção de Screen);
  o candidato verifica a cadeia usando um snapshot já construído. Não mede
  reconstrução integral do scanner, leitura de disco, treino ou inferência;
  P50/P95 não devem ser extrapolados para Morpheus.
- Testes exclusivamente sintéticos, Python 3.12.16 Linux x86_64.
  A qualificação privada nativa é registada separadamente, nunca publicada.

A recusa conserva todos os artefactos para diagnóstico. A retoma depende do
recibo externo confiável; não recalcular o tip a partir de uma cadeia não
confiável, não apagar ou substituir um checkpoint.
