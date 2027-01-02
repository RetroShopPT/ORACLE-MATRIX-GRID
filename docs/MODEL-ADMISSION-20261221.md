# Política experimental de recomendação de modelos — 21/12/2026

A função é pura e consultiva. Não carrega modelos, não faz despacho, não cria leases e não altera a produção. Um chamador deve fornecer medições independentes e comparáveis (mesmo domínio, holdout e percurso), limites de aceitação já autorizados, revisão, pico de memória e capacidade atual. Não equivale a uma aquisição de lease. Windows mantém prioridade interativa; Linux suporta trabalho independente; Mac exige alimentação. Ausência de evidência ou capacidade implica adiamento.

## Evidências
- Linux CPU, comparação anterior Qwen2.5 0.5B e Qwen3 0.6B: ambos 0/24 respostas certas no mesmo teste exato. Qwen3 completou 22/24 contra 24/24; P50 total 1670,3 contra 543,885 ms; TTFT emparelhado 334,667 contra 415,108 ms. A rapidez no primeiro token não justifica a escolha.
- Windows, holdout independente v44 M68K previamente congelado de 20 problemas, reconstruído e comparado com a referência C e o SHA do ensaio anterior: modelo base e adaptador 5/20, sem ganho; a ferramenta exata já existente resolve 20/20.
- Comparação alternada no mesmo caminho da ferramenta, 20 repetições de 20 casos: batch existente 20/20, batch + recomendação 20/20. P50 de lote 0,23045 → 0,25890 ms; P95 0,28190 → 0,26880 ms (nearest rank). O P50 piorou 0,02845 ms; sem ganho de latência demonstrado. A recomendação apenas consome a verificação de resultado já existente no ensaio; não constitui um verificador geral nem reproduz o percurso HTTP ou o modelo.
- 10/10 testes de política no Windows e 10/10 no Linux, além do ambiente isolado de desenvolvimento. Testes sintéticos não representam ganhos de modelo.
- Nenhuma alteração de modelo, versão, treino, fila, gate ou routing de produção. Nenhum trabalho despachado por GRID. O objetivo é evitar recomendar um modelo rápido mas incorreto e separar precisão da ferramenta e dos pesos.

Próximos passos: medir e verificar metadados de RAM/VRAM, lease e latência por modelo e domínio antes de integração experimental com o coordenador existente; usar a prova específica de ferramenta, nunca o resultado esperado do holdout em produção. Não admitir modelos com evidência insuficiente; manter o candidato v44 pendente de avaliação de aprendizagem independente.
