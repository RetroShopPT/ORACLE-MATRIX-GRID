# MOVE.B — comparação emparelhada do percurso Morpheus (22-12-2026, 01 UTC)

## Âmbito e reprodução
Continuação do benchmark anterior, `docs/COMPETENCY-MOVE-ROUTE-20261222.md`. Apenas os três índices pré-selecionados (0, 7, 15) do mesmo holdout congelado (SHA-256 `8ddbaeb986cfe2b2b38cde15890623090d3dc6b9e2683e3b4e60b692b0bd60ae`), gateway SHA-256 `9fa7c8c15ae8f3d51d6c16d2910513265f165b9c97422b380f8c824f81f8a1b7`. A execução verificou as identidades, a inexistência de pares anteriores, a separação de avaliação e a equivalência dos módulos de rota. Não repetiu os 32 pedidos de transporte nem treinou modelos.

Percurso: Handler real num servidor isolado em loopback, JSON, mesma mensagem, AUTO, máximo 24 tokens. Referência: router nativo Windows, Llama 3.1 8B (tag `llama3.1:8b`); candidato: ferramenta determinística validada previamente em C e rota tipada opt-in. Admissão existente antes de cada pedido, sem modificar locks/gates. As três respostas nativas tiveram HTTP 200, router completed e finish length; as três da ferramenta tiveram HTTP 200, resultado exato e finish stop.

| Métrica | Nativo | Ferramenta |
|---|---:|---:|
| Pares válidos | 3 | 3 |
| Exatos | 0/3 | 3/3 |
| Finish stop | 0/3 | 3/3 |
| P50 total JSON | 82 920,925 ms | 13,140 ms |
| P95 total JSON (máximo de n=3) | 84 009,401 ms | 17,829 ms |

P50 aproximadamente 6311 vezes menor neste subconjunto. Não generalizar: n=3, mesmo limite de tokens, não é precisão geral ou ganho de pesos; a referência terminou por limite de geração. Não se mediu TTFT nativo, P99 significativo ou percurso iPhone. A revisão/digest exata do modelo quantizado não foi capturada neste ensaio, pelo que a identidade disponível é a tag observada. O teste full-route anterior está documentado separadamente; não contar como novos exemplos. Não houve promoção, mudança de routing de produção, novo treino ou alterações ao runtime Faithful/XTREME.

## Qualificação de evidência
`labs/competency-move-route/pair_evidence.py` agrega apenas pares com HTTP 200, router nativo completed, modelo identificado e medidas válidas. A saída separa incompletos e não tentados; uma resposta errada mas concluída continua no denominador. Exatidão e finish stop são separados. O chamador deve validar os hashes congelados antes da agregação. Não calcular aceleração para zero pares.

```sh
cd labs/competency-move-route
python -m unittest -v test_pair_evidence
```

10/10 testes em Windows e 10/10 em Linux (execução direta isolada, não despacho GRID). A mesma função validou os três pares reais contra os artefactos locais e os agregados da execução. Nenhum prompt, resposta, caso individual do holdout, configuração privada ou base local publicado.

## Próximo passo
Hipótese MOVE.B cumprida no escopo de ferramenta experimental. Manter a fila de remediação de aprendizagem pendente; não repetir os pares ou os treinos answer-only. Selecionar uma competência ARM64 com referência compilada ou hipótese Faithful independente após verificar alterações e leases; avaliar erro de subpasso e ferramenta/modelo separadamente. Nenhuma promoção automática.
