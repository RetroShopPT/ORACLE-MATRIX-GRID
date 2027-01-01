# MORPHEUS / NEO — validação de frames NDJSON do benchmark (23/12/2026)

**Estado:** experimental e isolado; não instalado. Base pública: `9e53d03c1750401942113e37a2048e200337ff7f`, blob de `model_probe.py` `3d66f57a9d660b23a406bb5cbc212ba70b15c3dc`.

## Hipótese e causa

No percurso de avaliação Ollama, `content or ""` mascara valores falsy que não são texto; o descodificador JSON aceita chaves duplicadas e constantes não JSON; outros formatos inesperados chegam ao checkpoint ou lançam exceções não classificadas. Uma resposta subsequente aparentemente correta não valida um frame anterior inválido. O ensaio deve interromper o pedido de resultado incerto, reter apenas o prefixo já validado e não enviar a pergunta seguinte.

Referência de contrato: [Ollama POST /api/chat](https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion) e [Streaming errors](https://github.com/ollama/ollama/blob/main/docs/api/errors.mdx), consultadas via Context7. São documentação do upstream, não atestação do binário local. Campos opcionais em falta e extensões não duplicadas são mantidos; texto, flag, razão presente e métricas consumidas têm tipos explícitos; razões terminais vazias ou ausentes mantêm a semântica histórica. Não se alteram os casos, prompts, configuração do protocolo, SSE llama, classificação, esquema ou política de execução. Só o percurso NDJSON nativo é endurecido.

## Testes, mesma referência e candidata

Python 3.12.16, Linux x86_64 isolado, SQLite temporário, protocolo 4 com residências artificiais, sem pedido a motor real. Pane no quarto pedido:

| Observação | Referência | Candidata |
|---|---:|---:|
| Frames inválidos (25 variantes) indevidamente admitidos; 24 pedidos e 24 linhas persistidas | 18 | 0 |
| Falha não classificada como ProbeInterrupted (prefixo 3 linhas) | 7 | 0 |
| Interrupção redigida em reading_stream, 4 pedidos, 3 linhas conservadas | 0 | 25 |
| Fluxos saudáveis / length incompleto (4 controlos) | 4/4 | 4/4 |
| HTTP loopback real, frame content=false no 4.º pedido | não interrompe | interrompe |
| Suite de regressão (110 testes prévios + 3 novos grupos) | 110 prévios + 1 grupo novo; 2 grupos novos falham | 113/113 |

Não houve interação com inferência real. O ensaio usa dados sintéticos e mocks de GPU; não comprova cancelamento no motor, recuperação após reboot, aprendizagem dos pesos nem melhoria da latência de resposta.

## Latência do parser (microbenchmark, não end-to-end)

`python -B bench_ollama_stream_shape.py` em cada árvore, 6 pares alternados, 300 amostras por árvore e par, 98 frames fixos (inclui thinking, 96 frames de conteúdo e terminal). A resposta e métricas sintéticas são verificadas em todas as amostras. Medianas dos P50/P95 de cada par: referência 171,934/1061,779 µs; candidata 383,406/1820,784 µs. A validação acrescenta ~0,21 ms ao P50 neste percurso; P95 variável por carga do ambiente. Não é uma aceleração; a melhoria demonstrada é impedir admissão de dados ambíguos.

## Conhecimento verificável

* Caso correto: `{"message":{"content":"","thinking":"example"},"done":false}`; conteúdo vazio string não equivale a ausência de resposta terminal.
* Contraexemplos: `{"message":{"content":false}}`, `{"done":false,"done":true,"done_reason":"stop"}`, `{"done":true,"done_reason":"stop","eval_duration":true}`. Rejeitar antes de guardar um resultado; bool não é duração, mesmo sendo subtipo de int em Python.
* Exercício: construir uma sequência de frames com uma resposta válida após o frame inválido; verificar que não existe quarta linha nem quinto pedido, mesmo se a resposta teria classificação exata. Distinguir erro de transporte/contrato de erro numérico do modelo.
* Caso limite: terminal length legítimo é incompleto, não erro de transporte. Sem alterar holdout ou treinar nestes testes.

Próximo passo: revisão, revalidação em Windows sob lease existente e comparação DeepSeek no conjunto congelado sem alterar modelos estáveis. Não promover, fundir, mudar versão ou modificar política. Rollback: descartar a branch experimental; não houve deploy.
