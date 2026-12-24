# NEO68K Faithful — diagnóstico causal de trace/IRQ no RTE 68000 (23/12/2026)

Referência experimental: [AmigaRecompKit PR #17](https://github.com/RetroShopPT/AmigaRecompKit/pull/17), commit `a84ff9c80e2ff7b0a286dc8fc9c51f8b718fc03a`. Código, witness, transformador e testes publicados nessa PR draft. Não modifica runtime, scheduler, modelo ou currículo.

## Comparação no mesmo percurso

Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`, GCC 14.2 em ambiente Linux x86-64 suplementar isolado, não job GRID. 24 576 casos sintéticos únicos, incluindo 12 288 controlos T inicial=0; 8 variantes de execução reproduzíveis. CPU MC68000; prefetch e Address Error ativados; IPL 1–6. Moira previamente qualificado, não recompilado neste ciclo.

| Métrica | Trace ON, IACK held original | Variante experimental |
|---|---:|---:|
| T inicial=1 e IRQ aceite, dois frames completos | 0/5376 | 5376/5376 |
| Todos os estados arquiteturais previstos | 19200/24576 | 24576/24576 |
| Controlos T inicial=0 | 12288/12288 | 12288/12288 |
| MOVEQ subsequente (T inicial=0, IRQ mascarado) | 6912/6912 | 6912/6912 |
| Estados desconhecidos | 0 | 0 |

O callback held por si só não resolve a discrepância. A restauração SR que verifica IRQ prematuramente limpa o trace pendente; um transformador restrito à revisão fixada testa a hipótese: restaura SR sem IRQ, trace, depois IRQ. Variante trace OFF idêntica ao baseline OFF em todos os resultados; 5/5 testes de transformação passam; fonte original intacta. Repetição independente da compilação reproduziu os resultados byte a byte. Uma medição temporal por variante (1,810781 s/1,474135 s) não constitui ganho de latência robusto. O teste não mede silício, ciclos de barramento, IPL7, outras instruções, XTREME ou treino.

## Conhecimento verificável

- Distinguir um IACK que limpa a linha de uma interrupção held; não atribuir divergência de harness ao runtime.
- Distinguir T inicial de T restaurado; validar os dois frames e os bytes escritos, nunca apenas PC.
- O resultado qualifica uma intervenção causal no emulador de referência, não um ganho dos pesos NEO nem precisão geral de um modelo.

Não há promoção, alteração de routing ou execução de treino adicional. Próxima validação: comparar com Moira fixado e realizar unwind dos próprios frames produzidos pela entrada da variante; confirmar regressões Faithful e XTREME. Preserva-se a rejeição segura até validação independente completa. A consulta/recuperação de factos e a melhoria de holdout serão registadas separadamente, sem publicar conversas, dados de treino ou avaliações privadas.
