# MOVE.B — comparação de um modelo alternativo instalado (21-12-2026)

Hipótese única: Qwen3-1.7B sem adaptador, modo thinking desativado,
podia melhorar a competência MOVE.B que o Qwen2.5-Coder-1.5B com adaptador
experimental não conseguiu resolver. Não se alteraram pesos, modelo ou
routing de produção.

## Comparação
- Windows, mesma GPU e percurso local Transformers, NF4 duplo, FP16 de
  cálculo, greedy, batch 4, mesmos pedidos diretos e limite 24 tokens
  (regressão 16 tokens). Modelos e templates/tokenizadores diferentes;
  baseline histórico de execução anterior, não A/B simultâneo.
- Qwen3-1.7B revisão `70d244cc86ccca08cf5af4e1e306ecf908b1ad5e`,
  licença Apache-2.0 observada no snapshot local, dois shards com
  tamanhos verificados. Sem adaptador. Qwen2.5-Coder-1.5B revisão
  `83c0546c452cd88e9908dcfa0968418d5e3da467`, adaptador
  `continuous-000184`.
- Holdout congelado, independentemente verificado novamente pelo C,
  16/16, SHA-256 `8ddbaeb986cfe2b2b38cde15890623090d3dc6b9e2683e3b4e60b692b0bd60ae`.
  Regressão ADD.B/SUB.B, hash
  `a7024acea227269f60cb98a0fd49c4b659aa6af7dabe211d0d66c9c19177379b`.
  Zero interseções reconhecidas nas 3552 chaves excluídas (incluindo os
  dois lotes de prática e os holdouts anteriores); 59500/60000 linhas
  v42 não reconhecidas pelo extrator, pelo que a ausência absoluta
  de contaminação não é garantida. Não publicar entradas/seed/respostas.
- Lease existente obtido após 58,750 s; não iniciado treino, nenhuma
  alteração dos gates ou do coordenador.

| Medida | Qwen2.5 adaptador | Qwen3 sem adaptador |
|---|---:|---:|
| MOVE.B estado completo correto | 0/16 | 0/16 |
| Estado não parseável | 0/16 | 16/16 |
| Regressão ADD.B/SUB.B | 1/4 | 0/4 |
| Geração total dos 16 casos | 20,486 s | 18,938 s |
| Mediana por batch | 5,110 s | 4,609 s |
| Carga | 8,031 s | 44,031 s |
| Pico PyTorch alocado (bytes) | 1717028864 | 1450546176 |

O modelo alternativo não resolveu qualquer estado completo e perdeu
o único acerto agregado na regressão. O formato inválido não permite
concluir que todos os valores numéricos isolados estejam errados.
Geração 7,56% mais curta, mas carga 5,48x mais demorada; tempos de
execuções sequenciais, não P50/P95 de Morpheus nem TTFT. O resultado
**rejeita** este modelo para a competência e configuração testadas,
não o classifica globalmente. Sem ganho de pesos nem promoção.

## Testes e reprodução
Windows e Linux 5/5 testes da qualificação, adulteração de holdout,
baseline inválido e interpretação correta da regressão (um agregado
igual não demonstra preservação dos mesmos casos). Linux teste direto,
não expedição GRID; Mac não usado. Referência C revalidada no Windows.
O harness usa a biblioteca `move_byte.py` da pasta
`labs/competency-move-byte`, copiada a partir do commit anterior.
`python -m unittest -v test_compare_direct`. A execução de GPU depende
do laboratório local já existente (linhagem, gates, locks, manifesto
congelado e resultado anterior) e apenas de modelos já armazenados.
Antes de executar, usar `model_eval.py prepare --verify-existing` do
laboratório anterior com os parâmetros privados originais. Executar
`compare_direct.py --root ROOT --baseline BASELINE_DIR` somente nesse
ambiente, nunca inferir que o clone contém os pesos ou dados de teste.
A verificação do manifesto não permite alterar o holdout comparado.

## Próxima hipótese
Parar as variantes textuais e a rotação de modelos por mera tentativa.
Avaliar, em staging, uma extensão estreita do percurso exact-route
anterior (era só extração de byte) à operação MOVE.B D1,D0 com entrada
tipada e CCR explícito. Rejeitar entradas ambíguas, verificar estados
contra C, medir o mesmo percurso HTTP/JSON/SSE com referência nativa
quando a admissão permitir. Ferramenta determinística não é precisão
do modelo isolado. Preservar a PR #14 Faithful, DBcc e XTREME.
