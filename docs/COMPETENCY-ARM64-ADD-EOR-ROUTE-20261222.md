# Morpheus — rota exata ARM64 ADD/EOR (22-12-2026)

Hipótese: a gramática fixa `W0=x, W1=y. add w0,w0,w1; eor w0,w0,w1; Unsigned W0?` pode ser resolvida sem geração e sem alterar os restantes percursos. As rotas v45 (tradução de uma instrução), trace_tool (uma instrução), low byte e MOVE.B não cobrem este bloco. A implementação apenas experimental reutiliza a referência de `a011436686b99ca2131ce653d40883e3b1f0bcf2` (C/Python e ARM64 nativo, 4265/4265), com soma modular seguida de XOR. Não abrange flags, outros registos, instruções ou texto livre.

## Evidências
- Windows: 11/11 grupos de testes unitários. Linux e Mac: 11/11 em cada nó, mesmos ficheiros SHA-256. Testes diretos isolados; não são jobs expedidos pelo GRID nem 33 casos únicos.
- Mesmo holdout congelado anterior, 12 pares exclusivos de avaliação (SHA-256 `ea069093e3aed12fb5af2a00cd8e701dd40a1634e2659d69f701932819ac28c7`); nenhum exemplo novo admitido. Referência independente C 12/12 no ciclo anterior. Não incluir pares/labels em treino ou publicação.
- Handler Morpheus real em processo isolado, loopback HTTP, sem alterações de configuração: JSON 12/12 exatas, HTTP 200 e finish stop; P50 2,192 ms, P95 2,633 ms. SSE 12/12 exatas, HTTP 200 e finish stop; P50 2,184 ms, P95 2,617 ms, primeiro conteúdo P50 1,981 ms, P95 2,339 ms. São duas execuções dos mesmos 12 casos, não 24 exemplos novos.
- Comparação de elegibilidade com as rotas anteriores: 24/24 delegações para sentinela (não é baseline de precisão do modelo). 13/13 controlos pelo mesmo Handler: low byte e MOVE.B intactos, recusa de formas não suportadas, parâmetros/contexto extra, orçamento insuficiente, opt-in desativado e origem não autorizada.
- O modelo anterior direto e assistido falhou 0/12 na avaliação batch (não no Handler). A comparação nativa JSON emparelhada de três casos pré-selecionados ficou adiada antes do primeiro pedido: a guarda existente terminou com `resources deferred`. Não há amostra nativa emparelhada, nem speedup comparável ao router, TTFT nativa, latência no iPhone ou ganho dos pesos.
- A elegibilidade é fechada: AUTO/Windows, uma mensagem de utilizador, decimal ASCII canónico uint32, orçamento 24–512, parâmetros permitidos; uma política recusada, não booleana verdadeira ou com erro delega sem executar a ferramenta. O callback de autorização no ensaio HTTP é um opt-in de teste, não uma instalação de gate de produção.

## Reproduzir os testes públicos
Na pasta `labs/competency-arm64-block`:
```sh
python -m unittest -v test_exact_arm64_block_route
```

O novo código não altera o gateway. Sem merge, promoção, treino, alteração de gates ou versão. O percurso nativo exige uma janela autorizada e a guarda real; não repetir treino/directo/subpasso rejeitados. Retomar apenas pares nativos pendentes ou, se a capacidade estiver ocupada, selecionar a próxima hipótese independente Faithful trace/IRQ/ARM64. 
