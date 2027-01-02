# M68K v44 · Exclusão de operandos herdados

Um painel gerado só com as exclusões do último lote pode repetir operandos de treino dos adaptadores anteriores. Este diagnóstico offline verifica a cadeia recebida antes da pontuação. Não executa inferência nem autoriza candidatos herdados no avaliador de adaptadores frescos.

## Comparação

Usámos três lotes regenerados, com 240 linhas de treino, 30 de validação e 30 de teste. Verificámos as ligações entre relatórios, os seis artefactos, os hashes do gerador, dos lotes e das divisões. A referência do último lote deu zero interseções. A comparação do mesmo painel com os dois antecessores encontrou duas por antecessor, todas no treino.

| Medida | Painel inicial | Painel revisto |
|---|---:|---:|
| Casos | 100 | 100 |
| Famílias com dez casos | 10 | 10 |
| Sobreposições com os três lotes | 4 | 0 |
| Sobreposições nos primeiros dois casos de cada família | 1 | 0 |

As posições 73, 74 e 79 (base zero) pedem o primeiro byte de MOVE.L para memória alinhada. A posição 80 pede o byte baixo de ROL.B após uma rotação. Para estas perguntas, dois registos diferentes podem produzir o mesmo operando relevante. As outras 96 posições ficaram intactas.

## Reprodução local

Executar `python -B -m unittest -v test_lineage_panel`. Os testes são sintéticos e incluem 300 verificações de posição e alias. Para a integração, usar o gerador e a projeção da mesma revisão verificada localmente.

1. Validar externamente os hashes dos relatórios, a cadeia até à raiz e os artefactos de cada adaptador. Excluir replay sem proveniência. Regenerar cada lote com o gerador v44 e conferir os hashes das divisões. A função recebe o manifesto independente por ordem do mais recente até à raiz.
2. Gerar dois painéis de controlo com as sementes 6102026 e 6102027 e o painel de referência com 6102028. Em cada passo excluir o último lote e os painéis já gerados. Gerar a reserva com 6102029 pelo mesmo processo.
3. Chamar `repair` com os lotes, o manifesto, os 200 controlos, a reserva, a projeção por pergunta e o hash inicial. Usar a primeira substituição livre da mesma família. Rejeitar uma reserva insuficiente. Confirmar também as projeções no resultado antes de qualquer avaliação.
4. Comparar ambos os painéis e os três lotes com a referência C11 independente. Obtivemos 500 correspondências em 500 comparações, incluindo 96 repetições entre painéis.

O diagnóstico só cobre as fontes e projeções verificadas. Não prova separação em relação a pré-treino, outras fontes ou equivalências fora dessas projeções. Nenhum modelo foi avaliado. A utilização em produção e os critérios de admissão permanecem inalterados. Para reverter basta descartar o painel derivado e conservar a referência.
