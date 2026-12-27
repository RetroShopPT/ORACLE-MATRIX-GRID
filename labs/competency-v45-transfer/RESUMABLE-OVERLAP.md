# NEO — rastreio retomável de uma fonte JSONL

A experiência anterior verificava sobreposição conservadora de operandos ADD.W, mas o percurso one-shot não persistia a posição nem os conjuntos de colisões. Um limite temporal podia descartar o trabalho, e a retoma exigia repetir o percurso. Esta experiência conserva exatamente a semântica do rastreador anterior: igualdade de prompt e colisão numérica em ocorrências distintas, sem combinar linhas distintas.

Para uma fonte JSONL estável, o módulo experimental fixa SHA-256 dos bytes, identidade da fonte, candidatos e motor; o cursor usa linhas físicas (incluindo linhas vazias). Cada lote devolve um recibo com as duas listas de IDs, linhas/processadas e hash do predecessor. Um novo processo restaura uma cópia com o mesmo conteúdo e um tip confiável obtido por leitura independente. O chamador deve publicar o recibo sem sobrescrever, verificar o hash, conservar o catálogo privado e adquirir os leases existentes. Nada é automaticamente admitido ao treino. Erro de formato, mudança de fonte, digest errado, pausa ou interrupção de lote não devolve um novo cursor. O lote não publicado terá de ser repetido.

## Referência e comparação

- 12 000 linhas sintéticas (repetições de padrões não são exercícios distintos), interrupção depois de 8192 linhas, lotes de 4096.
- One-shot: 20 192 linhas processadas incluindo o trabalho abandonado; retomável: 12 000, menos 8192 (40,57%). Mesmos conjuntos de coincidências exatas e numéricas, mesmos 80 candidatos rejeitados.
- 15 repetições alternadas: P50 268,373 → 157,667 ms; P95 299,970 → 184,275 ms. Serialização do recibo e reconstrução do snapshot incluídas, fsync e E/S de disco excluídos. Não é uma aceleração de inferência nem estimativa para produção.
- 107/107 testes, incluindo 11 novos; processo filho interrompido realmente por exit 79 durante o segundo lote, recibo prévio inalterado; outro processo retoma os mesmos resultados. Casos de mudança do conteúdo, pool, motor, identidade de fonte, tip, formato, pausa, linha vazia e colisões entre lotes.
- A referência é a semântica do PR anterior, não uma mudança dos gates. Executar no diretório: `python -m unittest discover -v`; `python bench_resumable_overlap.py`.

## Limites

O chamador deve proteger o tip confiável e não aceitar hashes recalculados a partir de recibos não confiáveis. O hash fixa bytes, não autoria nem proveniência. Snapshot em memória (limite 32 MiB para os bytes; a lista de linhas amplia memória), linhas até 128 KiB e lote até 8192 linhas. Fonte JSONL única, não array JSON, não histórico dinâmico nem corpora desconhecidos; não certifica disjunção, nem restauro após perda de energia, nem atomicidade multi-ficheiro. Não expõe dados reais ao repositório, e não muda a produção. O próximo passo é persistir pool privado e manifestos por fonte, retomar a leitura sob leases, e só congelar avaliação quando a cobertura e proveniência forem verificadas.
