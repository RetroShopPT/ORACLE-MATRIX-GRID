# Avaliação emparelhada — 26/12/2026

Continuação experimental da PR #45, sem mudança do modelo ativo.

- O lote real anteriormente reconstruído tem 7/7 coincidências semânticas de seleção em cada split interno de validação e teste; isto torna o ganho interno insuficiente como prova de transferência. Não prova que o modelo tenha memorizado o menu.
- Novo holdout congelado localmente, com 48 casos contrastivos (3 grupos, 10 alvos, teto do atalho de menu 12/48) e 20 casos numéricos. O rastreio do banco de duas gerações (60.000 entradas) e packs prévios (280 linhas) não detetou sobreposição exata ou projetada. Verificação local de prática por identidade textual; não é garantia de ausência de exposição no pré-treino. Holdout, respostas e parâmetros de geração dos casos permanecem privados e excluídos do treino.
- O avaliador genérico alterna AB/BA sobre os mesmos prompts e lotes. Não fornece as respostas esperadas ao gerador; exige evidência de conclusão e rejeita lotes parciais. Reporta ganhos/regressões por família e estatísticas de tempo por lote, não TTFT do cliente.
- 6/6 grupos de testes unitários em ambiente isolado Windows e 6/6 em ambiente independente x86_64. São testes do avaliador, não da qualidade do modelo.
- A tentativa de inferência real foi adiada por indisponibilidade de lease, antes de carregar o modelo; zero pares reais concluídos, sem métricas de qualidade ou de latência de inferência. O freeze local foi concluído anteriormente sob locks existentes. Não repetir o freeze nem treinar novamente com os exemplos rejeitados.
- Próximo passo: reutilizar o mesmo holdout congelado e comparar base e adaptador sob lease, parâmetros idênticos e gates ativos. Sem promoção, merge, novo treino ou alteração de produção.
