# NEO68K Faithful — RTE/trace, 23/12/2026

[AmigaRecompKit draft PR #17](https://github.com/RetroShopPT/AmigaRecompKit/pull/17),
commit `eef3e0998b8aa26f7482ad4ef87d202e1e00378f`.
[Teste e referência](https://github.com/RetroShopPT/AmigaRecompKit/blob/eef3e0998b8aa26f7482ad4ef87d202e1e00378f/docs/NEO68K-FAITHFUL-RTE-TRACE-REFERENCE.md).

No MC68000, T inicial=0 e sem IRQ pendente, RTE restaura T de um
frame curto; a primeira instrução subsequente é traçada, não o próprio
RTE. Verificámos também a troca de pilha supervisor/utilizador
e a reentrada em supervisor no trace. Comparação no mesmo conjunto:
2048 casos únicos, 1024 controlos T=0, 1024 T=1. A regra ingénua
pós-instrução T falha os 1024 T=1 na fronteira RTE. Musashi com trace
OFF passa 1024/2048, ON 2048/2048; Moira passa 2048/2048.
Ambos os builds passam os 2048 estados RTE; as fronteiras de trace
foram qualificadas antes de avançar. Regressões repetidas NOP trace
1024/1024, MOVE.B 8192/8192 por referência.

Execução direta isolada Linux com locks e guardas existentes, 0,13 s
por modo, RSS 9436/9504 KiB. Não é job despachado por GRID nem
latência Morpheus. Nenhuma alteração Faithful/XTREME, produção, gates,
currículo, treino, promoção ou versão. Remediação de aprendizagem
M68K permanece pendente de avaliação independente em casos inéditos;
o witness não é dataset de treino. Qualificação limitada a RTE com
T inicialmente limpo, frame curto, sem IRQ, não equivalência integral.

Comparação de famílias de modelos adiada por margem e lease do
Windows; preservar holdout congelado. Próximo passo: comparação
Qwen/Llama no mesmo percurso quando elegível; qualificar RTE com IRQ
pendente ou trace/IRQ quando não elegível, sem repetir esta hipótese.
