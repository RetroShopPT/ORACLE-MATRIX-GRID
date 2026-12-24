# NEO / NEO68K Faithful — retorno trace + IRQ, 23/12/2026

Evidência conjunta, sem alteração do runtime, encaminhamento de modelos,
gates ou versões. Dois frames curtos MC68000 são construídos de forma
determinística como fixture; IRQ desligada antes de executar os RTE.
Não confundir este teste do retorno com a entrada de exceção divergente
já documentada. Referência Motorola M68000UM/AD rev. 8, §§6.2.3 e 6.3.8,
figura 6-5.

| Métrica | OFF | ON |
|---|---:|---:|
| Primeiro RTE (ambas referências) | 5376/5376 | 5376/5376 |
| Segundo RTE (ambas referências) | 5376/5376 | 5376/5376 |
| Retorno + MOVEQ + trace quando T=1 | 2688/5376 | 5376/5376 |
| Estado desconhecido | 0 | 0 |
| Tempo do witness (s, único ensaio) | 0,28 | 0,32 |

Moira concorda com todos os 5376 estados esperados; Musashi ON também.
OFF omite o novo trace em 2688 casos. Pré-validação bytewise independente
5376 casos; sete regressões de referência idênticas à saída anterior.
Linux executou diretamente com lease de setup e worker adquirido; não
foi job despachado pelo GRID. Nenhuma alteração de código de produção.
Windows adiou avaliação Qwen/Llama por insuficiência de margem GPU;
nenhuma precisão/latência comparável dos modelos nem treino foi medido
neste ensaio. Mac sem recursos/energia verificados. Não admitir fixtures
ao treino; conhecimento técnico revisto separado de aprendizagem de pesos.

Detalhes e código em AmigaRecompKit PR #17, commit 5e87c93e924d254d1953bdc64a289b277a5c81af.
A rejeição conservadora da entrada trace+IRQ mantém-se em vigor.
