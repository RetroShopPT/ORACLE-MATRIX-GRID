# Avaliação comparável de modelos — 21/12/2026

## Hipótese e limites
Uma resposta curta, rápida e completa não é necessariamente correta. A bateria avalia apenas operações exatas; a inferência corre no nó local, sem RAG/ferramentas, sem treino, sem promoção, sem alterações de routing. Não é uma medição end-to-end do Morpheus. A geração sintética não demonstra ausência de sobreposição com pré-treino. A seed real e os itens/respostas de avaliação ficam nos registos locais, não integram treino. Não interpretar duas execuções dos mesmos 24 casos como 48 exercícios únicos.

## Referência e comparação
Qwen2.5-Coder-0.5B-Instruct Q4_K_M; GGUF SHA256 1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32. Linux CPU, 2 threads, contexto 1024, loopback SSE, temperatura 0, limite 96 tokens, sem histórico. Modelo e runtime já presentes; processo temporário terminado. Não foi expedido via GRID. Suite SHA256 39a7038edf2c143a7485f273083fafa8ed7e541616f82f027f5167a456d0f04f.

| Métrica | Inicial | Diagnóstico (mesmos casos) |
|---|---:|---:|
| Respostas exatas e completas | 0/24 | 0/24 |
| Respostas completas | 24/24 | 24/24 |
| TTFT conteúdo P50 (ms) | 407.489 | 415.108 |
| TTFT conteúdo P95 (ms) | 686.600 | 695.081 |
| Total P50 (ms) | 536.259 | 543.885 |
| Total P95 (ms) | 947.371 | 977.127 |
| Tokens/s mediana (servidor) | 30.727 | 30.454 |
| Startup (s) | 1.015 | 1.014 |
| RSS pico (KiB) | 596632 | 597488 |

Diagnóstico: 20 inteiros diretamente incorretos, 4 formatos não exatos/ambíguos; 0 possíveis correspondências de formato identificadas pelo classificador. Por domínio M68K 0/8, ARM64 0/8, programação 0/4, problemas numéricos PT 0/4 (não é teste linguístico abrangente). 24/24 referências recalculadas independentemente. 15 grupos de asserções do runner aprovados, incluindo truncamento e conteúdo vs raciocínio; adapter Ollama testado com frames sintéticos, ainda não em inferência real neste percurso. P95 nearest-rank amostra pequena; P99 não estimado. Nenhuma melhoria do modelo demonstrada. Não usar este resultado para generalizar a todas as tarefas do modelo.

## Evidências anteriores, de escopo diferente
OLIE candidato continuous-000184: holdout independente anterior a9fedd63c904bb89605160844358b59c228d5f85cfe40e90fe63fc2df61e7d9f, baseline 5/20, candidato 5/20, 0 ganhos/0 regressões por acerto, geração 9.704→10.295 s (+6.1%), sem promoção. Não comparar diretamente com a bateria de 24 casos. Último ciclo do coordenador: ferramentas determinísticas M68K 30/30 e ARM64 30/30, sem treino ou promoção; não são scores de modelo.

## Próxima ação
Usar a mesma suite privada, SHA e condições de avaliação, um modelo por vez após autorização do lease e margem de recursos. Inventário Windows: Qwen3 0.6B, Gemma3 4B, Llama3.1 8B, Mistral 7B, Qwen2.5-Coder 7B, DeepSeek-R1 8B, GPT-OSS 20B, Devstral 24B. Nenhum destes oito foi avaliado nesta bateria; sem dados comparáveis, não atribuir ganhos. Modelos maiores exigem avaliação de capacidade, contexto e configuração; latência de CPU e GPU não equivale a ganho de motor. Não iniciar segundo scheduler. Guardar versão/digest, backend, hardware, contexto, modo de raciocínio efetivo, carga/temperatura, latência fria e quente e holdout. Em backends com raciocínio, orçamento de 96 tokens pode truncar; documentar e testar política equivalente antes de ranking. O runner não obtém lease: execução manual só em ambiente isolado/explicitamente autorizado. Não agir sobre modelos de produção nem enviar conteúdos privados; não treinar com estes casos. Próxima hipótese: Qwen3 0.6B, quando houver lease; depois outros modelos sequencialmente.
