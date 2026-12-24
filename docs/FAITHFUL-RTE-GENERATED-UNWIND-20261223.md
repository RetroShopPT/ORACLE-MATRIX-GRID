# NEO68K Faithful — qualificação da composição de frames gerados (23/12/2026)

[AmigaRecompKit PR #17](https://github.com/RetroShopPT/AmigaRecompKit/pull/17), commit `156506c2e36b0f746cab882f8f242576b4c764c2`. Continua a investigação da prioridade trace/IRQ no RTE MC68000, sem alteração ao runtime.

Testados Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd` e Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824` (Moira recompilado). Linux x86-64, GCC 15.2; 12 288 estados iniciais, 17 664 pares estado/percurso (dos quais 5376 estados IRQ aceite percorrem dois cenários de libertação). Teste direto isolado, não job expedido pelo scheduler.

| Métrica | Musashi original ON/held | Variante isolada | Moira |
|---|---:|---:|---:|
| Sequências finais corretas | 6912/17664 | 17664/17664 | 17664/17664 |
| IRQ aceite e libertação imediata | 0/5376 | 5376/5376 | 5376/5376 |
| Dois ciclos IRQ held e unwind após libertação | 0/5376 | 5376/5376 | 5376/5376 |
| Reentradas corretas | 0/10752 | 10752/10752 | 10752/10752 |
| Controlo mascarado | 6912/6912 | 6912/6912 | 6912/6912 |

O baseline não possui segundo frame: rejeitado sem semear manualmente nem reparar o estado. A variante e Moira concordam em todos os percursos, verificando registos, frames, sentinelas, escritas e MOVEQ posterior, com novo trace se T restaurado=1. Zero divergências desconhecidas após corrigir o próprio witness: inicialmente confundia bytes stale do frame removido com a sentinela antes da entrada. O erro do teste não era falha de Moira. É agora uma regressão explícita do estado completo.

Medição única por execução, baseline 0,93 s, variante 1,08 s, RSS 9904 KiB: não é comparação de desempenho equivalente (o baseline termina cedo nos percursos rejeitados). Sem ganho de pesos ou inferência Morpheus. Nenhum dado de avaliação admitido ao treino, nenhum modelo promovido nem gate alterado. O resultado qualifica a referência, não garante comportamento do silício. Mantém-se a rejeição segura no runtime e a necessidade de CTest Faithful/XTREME, ARM64 e outros casos ainda por qualificar.
