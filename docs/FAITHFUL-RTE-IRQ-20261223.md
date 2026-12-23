# NEO68K / NEO — RTE com IRQ pendente, 23/12/2026

[AmigaRecompKit draft PR #17](https://github.com/RetroShopPT/AmigaRecompKit/pull/17),
commit `8cfa94a8bd00f89947be6d9eceed308f3181fc9c`.
[Witness e reprodução](https://github.com/RetroShopPT/AmigaRecompKit/blob/8cfa94a8bd00f89947be6d9eceed308f3181fc9c/docs/NEO68K-FAITHFUL-RTE-IRQ-REFERENCE.md).

Com T inicial=0, máscara inicial=7 e IPL 1–6 mantido, RTE restaura
SR e PC. Se IPL exceder a máscara restaurada, a IRQ precede a primeira
instrução do alvo. O frame curto contém SR restaurado (incluindo T)
e PC do alvo. Se IPL ficar mascarado, NOP/trace conserva o comportamento
qualificado antes. Não confundir T restaurado com trace já pendente.
As APIs diferem na fronteira: Musashi processa IRQ durante RTE;
Moira expõe SR/PC restaurados e aceita IRQ na chamada seguinte.

| Medição | Resultado |
|---|---:|
| Casos únicos, mesma matriz de inputs | 12288 |
| Regra que ignora IRQ | 6912/12288 |
| Moira | 12288/12288 |
| Musashi trace OFF (controlo negativo) | 8832/12288 |
| Musashi trace ON | 12288/12288 |
| IRQ aceite antes da instrução do alvo | 5376/5376 |
| NOP trace / MOVE.B repetidos por referência | 1024 / 8192 |
| RTE sem IRQ repetido, trace ON | 2048/2048 |

Linux direto, locks existentes, OFF/ON 0,73/0,74 s, RSS 9496/9476 KiB.
Não é job despachado por GRID nem ganho de latência Morpheus.
Sem alteração de runtime Faithful/XTREME, produção, gates, currículo,
modelos ou versões. Esta qualificação não prova timing físico, IPL7,
RTE com T inicial=1 ou IRQ durante acesso ao barramento. Testes não
admitidos ao treino. Próximo passo Faithful: T inicial=1 e IRQ simultânea,
com frames encadeados. Comparação Qwen/Llama continua adiada por margem
GPU indisponível no Windows; manter o holdout e o contrato de residência.
