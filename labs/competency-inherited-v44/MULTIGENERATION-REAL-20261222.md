# M68K v44 — avaliação multigeração real (22/12/2026)

Continuação de MULTIGENERATION-20261222.md. A auditoria real identifica cinco
gerações de um adaptador experimental. O identificador de uma entrada da fila
de remediação NÃO é o SHA-256 do relatório: a referência recusou-o corretamente.
Foi calculado e fixado o SHA-256 dos bytes do relatório real; verificaram-se
todos os links, artefactos, splits e a avaliação anterior da raiz. A referência
de duas gerações recusou a cadeia profunda (4,31 ms); o novo verificador
verificou 5/5 (257,52 ms) e regenerou 500/500 chaves únicas (19,79 ms).
Não se trata de um ganho de latência da inferência.

## Holdout e testes

`freeze_selection.py` conserva o conjunto de regressão anterior quando os
operandos não se sobrepõem à linhagem/prática; seleciona duas perguntas novas
por cada uma das dez famílias, sem observar as respostas do modelo.
`prepare_multigeneration.py` usa o gerador e referência C existentes e adapta
o verificador ao comparador pai/filho. O comparador original continua com
o verificador de duas gerações por omissão.

- 31/31 testes no ambiente isolado, Windows e Linux (9 novos + 22 anteriores).
  Linux direto com locks existentes, não execução GRID.
- 500 linhas reais (400 treino, 50 validação, 50 teste) da linhagem; 60 linhas
  de prática; 398 linhas de pools anteriores, 348 reconhecidas pelo projetor,
  50 não reconhecidas (exclusão exata); mais 32 chaves de pares MOVE.B.
- 20 casos novos sem colisões de prompts ou chaves reconhecidas nos conjuntos
  excluídos; 18/20 de regressão mantidos; 38/38 validados por referência C.
- 30 000 prompts do banco v44 também excluídos exatamente; 0 colisões exatas,
  8/20 projeções coincidem com o banco potencial completo, não com os
  splits comprovadamente herdados. Não se pode afirmar independência de
  todo o pré-treino ou de representações desconhecidas, nem admitir estes
  casos ao treino. Os conjuntos e sementes permanecem locais.

## Resultado de inferência no mesmo percurso

Windows, Qwen2.5-Coder-1.5B-Instruct local, mesmo modelo base, quantização,
tokenizer, prompt, lote de quatro e geração determinística. Pai imediato vs
filho, apenas modelo, sem ferramentas. Primeiro pedido adiado por lock;
segundo adquiriu o lease autorizado e concluiu.

| Métrica | Pai | Filho |
|---|---:|---:|
| Novos exatos | 2/20 | 4/20 |
| Erros numéricos novos | 18 | 16 |
| ADD.B carry (novos) | 0/2 | 2/2 |
| Regressão exata | 4/18 | 4/18 |
| Geração total dos 38 itens | 22,030 s | 21,689 s |
| Mediana por lote | 2,672 s | 2,649 s |

Nos novos: dois ganhos, nenhuma perda; na regressão: um ganho e uma perda.
Carregamento comum 8,281 s; pico de memória alocada 1 702 453 760 bytes.
Precisão absoluta baixa (20% novos); amostra pequena e perda individual
na regressão. Não declarar melhoria robusta, nem promover ou alterar treino.
A ligeira diferença temporal não prova aceleração de Morpheus end-to-end.
Próxima hipótese: transferência ADD.B carry por competência num conjunto
novamente disjunto, com casos-limite e regressões anteriores, sem repetir
o candidato answer-only rejeitado. Comparação de famílias Llama/DeepSeek/GPT
continua condicionada aos recursos/lease.

Nenhum modelo, currículo, gate, serviço ou configuração ativa alterados.
