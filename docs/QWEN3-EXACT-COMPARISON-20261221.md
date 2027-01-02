# Qwen3 0.6B vs Qwen2.5-Coder 0.5B — 21/12/2026

## Hipótese
Um modelo generalista pequeno pode melhorar precisão mantendo latência baixa. Comparação experimental, não treino de pesos nem promoção.

## Proveniência
- Qwen3-0.6B-Q4_K_M, [repositório oficial](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/tree/ef4088322893040952513f532f736ddeab518403), licença Apache-2.0, revisão ef4088322893040952513f532f736ddeab518403.
- GGUF 396704416 bytes, SHA256 b0638f08417a2d3c8652760462eb5407c6e30173cf9608ad0820757a281eea0e verificado antes da inferência. É uma variante experimental distinta do artefacto Ollama já inventariado no Windows.
- Qwen2.5-Coder-0.5B-Instruct-Q4_K_M SHA256 1d9614638d18024d0fbb36575a15f1302a3adf044df10345688ec4f6e1c4ff32.
- Suite privada SHA256 39a7038edf2c143a7485f273083fafa8ed7e541616f82f027f5167a456d0f04f; mesmos 24 casos, ordem, seed, runner e referências. Nenhum caso novo de treino ou avaliação. Seed e itens não publicados.
- Mesmo Linux CPU, llama-server existente, 2 threads, contexto 1024, limite de 96 tokens, temperatura 0, streaming loopback e processos separados. Qwen3 com modo thinking desligado explicitamente (`--reasoning off --chat-template-kwargs '{"enable_thinking":false}'`), sem alterar mensagens. Templates/tokenizadores dos modelos são próprios; a configuração de amostragem gulosa comum não é a recomendação universal do fabricante.
- Worker idle e guardas de disponibilidade verificadas; lock de instalação experimental próprio existente; processo temporário terminado. Não foi trabalho expedido pelo GRID. Nenhuma alteração de modelo ou routing em produção.

## Resultados
| Métrica | Qwen2.5-Coder (execução diagnóstica anterior) | Qwen3 |
|---|---:|---:|
| Respostas exatas e completas | 0/24 | 0/24 |
| Respostas completas | 24/24 | 22/24 |
| TTFT conteúdo P50, 22 pares concluídos | 415.108 ms | 334.667 ms |
| TTFT conteúdo P95, 22 pares concluídos | 695.081 ms | 421.889 ms |
| Total P50, 22 pares concluídos | 543.885 ms | 1670.300 ms |
| Total P95, 22 pares concluídos | 977.127 ms | 3819.615 ms |
| Mediana tokens/s (amostras próprias) | 30.454 | 22.965 |
| Pico RSS KiB | 597488 | 955224 |
| Startup | 1.014 s | 1.767 s |

Precisão +0 pontos percentuais, 0 acertos ganhos e 0 perdidos (ambos 0). Duas respostas deixaram de concluir no candidato. TTFT mediano -19.38%; total mediano +207.11% nos mesmos 22 pares completos. Nos 24 casos Qwen3 teve 3 inteiros errados, 19 não exatos/ambíguos e 2 incompletos. M68K 0/8, ARM64 0/8, programação 0/4, numéricos PT 0/4. 24/24 referências verificadas independentemente. P95 de amostra pequena; sem P99.

## Testes
15 grupos de asserções do runner + 8 do comparador emparelhado (escopo, identidade dos casos, consistência de resultados e comparação apenas das respostas completas partilhadas). Nenhuma reexecução do conjunto anterior desnecessária. O comparador valida campos declarados, não prova por si só identidade de todos os parâmetros de execução.

## Decisão
Rejeitar a hipótese de vantagem para cálculo exato neste percurso. Não extrapolar para conversação, programação aberta ou raciocínio com thinking ligado; não houve melhoria de aprendizagem. Usar ferramentas determinísticas verificadas quando aplicáveis, sem confundir a precisão da ferramenta com a do modelo. Manter a variante experimental isolada; próxima hipótese: avaliar Llama 3.1 8B no nó com capacidade e lease autorizados, antes de qualquer ensaio de modelo pesado, ou retomar hipótese Faithful pendente se não houver recursos. Não criar um segundo scheduler.
