# Morpheus — comparação nativa emparelhada ARM64 ADD/EOR (22-12-2026)

Continuação da experiência de `2e141b25dcbfbfca770b26c9dcd1d54e9776d97d`: o transporte já estava validado e os três pares nativos ficaram adiados pela guarda de recursos. Não repetir a bateria de 24 pedidos nem as experiências de aprendizagem rejeitadas. Retomar unicamente os três índices pré-fixados, no holdout congelado (12 casos, SHA-256 `ea069093e3aed12fb5af2a00cd8e701dd40a1634e2659d69f701932819ac28c7`, sem admissão para treino). Verificar identidade da referência, gateway e código de rota antes da comparação. Caso de avaliação, labels, respostas do modelo e configuração permanecem locais.

## Windows-01 — resultado medido de ponta a ponta no Handler isolado (loopback JSON)

| Métrica | Gateway nativo (Llama 3.1 8B) | Rota determinística experimental |
|---|---:|---:|
| Pares válidos | 3 | 3 |
| HTTP 200 | 3/3 | 3/3 |
| Inteiro exato | 0/3 | 3/3 |
| Terminação normal (stop) | 0/3 | 3/3 |
| P50 total | 84682,486 ms | 2,268 ms |
| P95 total (nearest rank) | 158801,956 ms | 19,811 ms |

As três chamadas ao router completaram e devolveram HTTP 200, mas atingiram o limite de 24 tokens (finish length); não equivalem a três falhas de infraestrutura nem a avaliação de capacidade com orçamento ilimitado. Comparação no mesmo pedido, mesmo limite e Handler real isolado, com o gateway inalterado; a rota candidata evita geração. Variabilidade nativa elevada (13,080 s, 84,682 s, 158,802 s), sem controlo de estado frio/quente; n=3, não extrapolar a P99, população geral, iPhone ou produção. TTFT nativa não medida (JSON). P50 observado ~37338x menor, exclusivamente neste percurso e conjunto; não é efeito sobre pesos. O baseline anterior batch Qwen não é o mesmo modelo nem percurso.

A guarda de admissão foi verificada antes de cada pedido, a execução nativa adquiriu a própria lease do router existente; os três pedidos foram sequenciais. Nenhuma geração fora do Windows; o fallback não-local do ensaio foi bloqueado. Sem alterar o scheduler, versão, produção ou gates. Sem treino, merge ou promoção.

## Qualificação reutilizável e regressões

`resume_evidence.py` reutiliza `pair_evidence.py`: valida identidade do holdout/gateway, subconjunto imutável, ausência de repetição de baseline já auditado, registos de execução, correspondência do diário e conclusão efetiva. Não contabiliza adiamento como erro de modelo. Ensaios de validação: 11/11 novos grupos e 10/10 regressões existentes em cada nó (Windows, Linux e Mac AC), 21 grupos únicos, não 63; execução direta e isolada, não despacho GRID.

Na pasta `labs/competency-move-route`:
```sh
python -m unittest -v test_resume_evidence test_pair_evidence
```

O conjunto de 12 era exclusivamente avaliação e permanece separado. O caso ARM64 ADD/EOR está demonstrado como ferramenta determinística candidata para este percurso limitado; não está resolvida a aprendizagem do modelo. Preservar todas as remediações de aprendizagem e a fila de prática. Não repetir os três pares em ciclos seguintes. Passar à próxima hipótese Faithful trace/IRQ (qualificar referências antes de modificar runtime) ou, se houver incidente de Morpheus, a esse incidente.
