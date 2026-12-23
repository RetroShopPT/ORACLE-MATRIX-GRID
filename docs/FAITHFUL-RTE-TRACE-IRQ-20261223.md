# NEO68K / NEO — RTE inicial T=1, prioridade trace/IRQ (23/12/2026)

Continuação da hipótese pendente, não uma nova ronda de treino. Qualificação
diferencial executada em Linux, ambiente isolado, leases existentes obtidos,
uma compilação/execução por modo. Não houve despacho pelo scheduler GRID.

[AmigaRecompKit PR #17 — commit b261fcdc162b791bd73dad0d239ba00183979626](https://github.com/RetroShopPT/AmigaRecompKit/commit/b261fcdc162b791bd73dad0d239ba00183979626):
witness C++, preflight Python, resultados, revisões fixadas, comandos e
contraexemplos. Manual Motorola M68000UM/AD rev.8 §§6.2.3/6.3.8.

| Resultado em 12288 casos únicos | trace OFF | trace ON |
|---|---:|---:|
| Moira igual ao esperado | 12288 | 12288 |
| Musashi igual ao esperado | 0 | 6912 |
| Qualificados por dupla referência | 0 | 6912 |
| IRQ elegível, apenas um frame no Musashi | 5376 | 5376 |
| Estados não classificados | 0 | 0 |

RTE executa inicialmente com T=1 e máscara 7; T restaurado pode ser 0
ou 1. Se IRQ fica elegível, trace deve preceder IRQ. O Musashi fixado
verifica IRQ ao restaurar SR e limpa trace pendente: há divergência
observável (SP e conteúdo do segundo frame), mesmo quando PC/SR finais
coincidem. Moira reproduz ambos os frames. Não generalizar nem utilizar
as divergências como casos validados do runtime.

OFF e ON 0,74 s cada; RSS 9440 e 9480 KiB. Regressões T inicial=0 com IRQ
reproduzem os hashes anteriores (12288 casos por configuração);
RTE sem IRQ 2048, NOP 1024, MOVE.B 8192, todas as verificações aprovadas.
Preflight 12288/12288 sintéticos, independente do modelo de linguagem,
não emulação nem validação de hardware.

**Decisão:** manter rejeição conservadora de 5376 casos e não alterar
Faithful, XTREME, routing, serviços, gates nem versões. A melhoria é
qualificação do teste de referência, não aprendizagem de pesos ou
latência Morpheus. Nenhum dado de avaliação passa para treino. Próximo
passo: qualificar retorno da dupla exceção/referência adicional e
preparar factos técnicos revistos, separados do holdout do NEO.
