# MOVE.B: avaliação de subtarefas curtas (21-12-2026)

Hipótese única: o modelo fixo, que falhou a decomposição longa anterior,
poderia resolver a extracção do byte e o CCR em duas respostas curtas,
sem receber a solução. A composição tipada preserva D0[31:8] e não corrige
nenhuma previsão. Se uma previsão for inválida, rejeita o estado completo.
Não é novo treino, execução de produção nem alteração do runtime Faithful.

## Protocolo e resultado
- Mesmo Qwen2.5-Coder-1.5B-Instruct, revisão
  `83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 duplo, adaptador
  experimental `continuous-000184`, congelado; greedy, batch 4.
- Novo holdout de 16 casos MOVE.B D1,D0, congelado e verificado antes da
  inferência, mesmo conjunto para ambos os percursos, referência C (16/16).
  SHA-256 `8ddbaeb986cfe2b2b38cde15890623090d3dc6b9e2683e3b4e60b692b0bd60ae`.
  3552 chaves reconhecidas excluídas (linhagens, v44, v42, prática,
  pools anteriores e 16 casos MOVE.B anteriores); zero intersecções
  reconhecidas. Entre 60000 linhas v42, 59500 não são reconhecidas pelo
  extractor de operações: não se afirma ausência absoluta de contaminação.
- Orçamento total de 24 tokens por caso, directo 24 vs 12+12, alternância
  de ordem por batch. Modelo sem ferramenta na resposta directa; composição
  assistida sem reparação das previsões. Valores/seed/respostas não publicados.

| Medida | Directo | Subtarefas + composição |
|---|---:|---:|
| Estados completos correctos | 0/16 | 0/16 |
| Byte correcto | 1/16 | 1/16 |
| CCR correcto | 2/16 | 0/16 |
| Formato inválido do estado | 0/16 | 16/16 |
| Geração total | 20,486 s | 14,939 s |
| Mediana por batch (soma das duas subtarefas) | 5,110 s | 3,743 s |

A subresposta byte foi parseável em 16/16; a subresposta CCR em 0/16.
O erro de extracção do byte permanece; o formato CCR não permite medir
correctamente a sua semântica isolada. Não contar formato inválido como
prova de erro numérico. A composição é correcta nos testes sintéticos
mas não cria resposta quando faltam operandos válidos. 0 ganhos, 0
regressões emparelhadas de estado completo. Regressão ADD.B/SUB.B,
mesmos quatro casos prévios: 1/4 -> 1/4. Referência independente C 16/16,
não precisão do modelo. Tempo de carga 8,031 s; pico de memória PyTorch
alocada 1 717 028 864 bytes. Geração assistida 27,1% mais curta, mas sem
uma única resposta completa correcta. Não é melhoria de serviço nem
TTFT/P50/P95 de Morpheus. Candidatura rejeitada. Nenhum optimizer update.

## Verificações e reprodução
Windows e Linux: 8/8 grupos de testes, incluindo 8192 combinações
byte/CCR, com rejeição de valores inválidos e sem reparar respostas.
Testes Linux directos, não jobs expedidos pelo scheduler; C independente
sobre holdout no Windows. Mac não utilizado por carga elevada.
A avaliação Windows obteve o mecanismo de admissão local já existente
após 38,406 s, sem treino concorrente iniciado por esta supervisão.
Não foram alterados o coordenador, locks, gates, modelos de produção,
filas nem os PRs do Faithful.

Cópia de `move_byte.py` e `reference.c` da pasta irmã
`labs/competency-move-byte` à pasta isolada; scripts da linhagem e
admissão já existentes no laboratório local, conforme PR anterior.
`python -m unittest -v test_short_tasks` (sem GPU).
O harness `model_eval.py prepare` exige seed privado e os seeds dos
pools locais anteriores; `--verify-existing` verifica o manifesto
imutável; `evaluate` usa o lock/gates pré-existentes. A execução é
offline e apenas em staging, não se pressupõe que o clone público
possua os pesos, os relatórios privados ou o manifesto.

## Próxima hipótese
Não repetir prompting longo, subtarefas textuais equivalentes nem
answer-only. Seleccionar um modelo alternativo já instalado, com margem
de recursos comprovada, e medir o mesmo holdout congelado e a regressão
pelo percurso directo idêntico, sem usar exemplos de avaliação no treino.
Se não houver modelo compatível ou lease, adiar. Considerar operação
determinística tipada (com rejeição segura) como ferramenta, não como
aprendizagem de pesos. Preservar a PR #14 Faithful e o limite DBcc.
