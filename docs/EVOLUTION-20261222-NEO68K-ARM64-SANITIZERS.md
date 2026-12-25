# NEO68K — validação adicional ARM64 nativa e sanitizadores (2026-12-22)

## Âmbito
Revisão do AmigaRecompKit: [PR #16](https://github.com/RetroShopPT/AmigaRecompKit/pull/16), `9cacb5a633367b0dbe5b1417ece2c69ccf33561b`. Os nove blobs de fonte de cada ensaio foram comparados com a árvore Git dessa revisão. Builds isoladas, execução direta nos nós (não são jobs expedidos pelo scheduler GRID), sem alteração de produção. OFF e ON correspondem à ausência/presença de `-DN68_FAITHFUL_KIND_EARLY_EXPERIMENT=1`; não representam uma alteração do modelo de linguagem.

## macOS/ARM64
Apple clang 21.0.0 (clang-2100.5.3.3). Build nativa `clang -arch arm64 -O2 -std=c11 [flag] neo68k_runtime.c neo68k_exception.c neo68k_runtime_test.c -o witness`, seguida de `./witness`.

| Métrica | OFF | ON |
|---|---:|---:|
| Compilação (s, observação única) | 0.738 | 0.331 |
| Execução (s, observação única) | 0.268 | 0.173 |
| Runtime misto | 9 passos, 142 ciclos modelados | igual |
| Opcodes candidatos no sweep | 10 701 | 10 701 |
| Cenários completos no sweep | 42 804 | 42 804 |
| Aritmética de domínios de relógio | 101 475 | 101 475 |
| Grupos de testes | 5/5 | 5/5 |

Os grupos de controlo, privilégio antes de fetch, STOP/IRQ, trace, guardas e fixtures de aritmética/DBRA também passaram. O sweep não é diferencial. Não interpretar duas configurações como dois conjuntos de casos únicos nem duas observações de tempo como ganho de velocidade. Esta execução não prova cobertura completa do JIT ARM64, XTREME ou Address Error.

## Linux
Referência regular (GCC/G++ 15.2.0) previamente concluída com o mesmo código e testemunhas, referências Musashi e Moira já compiladas. Candidato de verificação: recompilar o runtime, exceções e testemunhas com `-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`, ligando as mesmas referências pré-compiladas (não instrumentadas). `ASAN_OPTIONS=detect_leaks=1` e `UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. Repetir OFF e ON. O primeiro ensaio Clang não ligou por ausência das bibliotecas de runtime ASan; a alternativa GCC, já instalada, completou ambas as configurações sem diagnósticos de sanitizadores.

| Cobertura por configuração | Regular | ASan+UBSan |
|---|---:|---:|
| DBcc três vias | 49 152 | 49 152 |
| DBcc ímpar condição verdadeira | 24 576 | 24 576 |
| DBcc ímpar rejeição conservadora | 24 576 | 24 576 |
| Guardas DBcc par / ímpar | 147 456 / 122 880 | igual |
| BRA self-loop três vias | 1 024 | 1 024 |
| BRA guardas denied-fetch | 192 | 192 |
| Execução DBcc OFF / ON (s) | 0.598 / 0.540 | 0.928 / 0.897 |
| Execução BRA OFF / ON (s) | 0.013 / 0.012 | 0.028 / 0.023 |

O total de casos diferenciais aprovados por configuração é 74 752 (49 152 + 24 576 + 1 024); as rejeições e guardas são contabilizadas separadamente. A latência instrumentada é esperadamente superior e não é benchmark de produção. As referências não instrumentadas limitam a conclusão às partes instrumentadas e às execuções observadas. Mantém-se a rejeição conservadora dos DBcc ímpares de condição falsa. Sem alegação de correção para Address Error/prefetch ou de melhoria de pesos/precisão de modelo.

## Próxima hipótese
Qualificar a comparação de modelos locais com o mesmo holdout congelado e percurso, apenas com recursos e lease; prosseguir a validação de limites arquiteturais e regressões XTREME quando elegível. Sem promoção, merge ou alteração de routing no presente ensaio.
