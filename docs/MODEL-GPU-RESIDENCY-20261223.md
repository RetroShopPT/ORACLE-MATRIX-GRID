# NEO / NEBU — amostragem de residência GPU após resposta (23/12/2026)

Hipótese única: o contrato experimental de residência anterior verifica a
observação **antes** do pedido mas pode guardar a resposta inicial ou final
sem comprovar a identidade/contexto/residência GPU após a geração. Uma
observação de nome não exclui revisão diferente ou offload para CPU.
Isto compromete a interpretação do futuro ensaio de comparação de modelos.

Referência exacta: `d53359cffebe434b1779a40a2b164e9ad8125064`.
Fonte técnica: Ollama [GET /api/ps](https://docs.ollama.com/api/ps),
[API types](https://github.com/ollama/ollama/blob/main/api/types.go),
[FAQ](https://docs.ollama.com/faq), consulta Context7 em 23/12.
O motor experimental local respondeu a consultas só de leitura de versão,
tags e processos: identidade e revisão verificadas; nenhum modelo residente.
Não se verificou um registo de modelo residente real nesta iteração.

## Alteração isolada e reversível

Opção independente `observe_processes` para o probe Ollama: o chamador
fornece snapshots reais do mesmo motor sob o lease existente. Sem criar
lease, carregar/descarregar modelos ou alterar gates, a opção verifica
exactamente um modelo, alias, digest, contexto 1024 e igualdade positiva
entre size e size_vram. O primeiro pedido começa com lista vazia e cada
pedido só entra no checkpoint quando o snapshot posterior confirma o modelo.
Uma lista ambígua, resposta inexistente, revisão diferente, contexto
distinto ou VRAM parcial impede a admissão. A falha posterior distingue-se
de adiamento pré-dispatch: houve pedido, mas a resposta não foi admitida.
O chamador deve confirmar o estado/recuperação do backend segundo protocolo
já autorizado; nunca apagar locks ou marcadores.

Novo protocolo de checkpoint 4, explicitamente incompatível com o protocolo
3 de observação antes do pedido; o modo anterior permanece disponível,
mas não é marcado como amostragem GPU verificada. Novo comparador valida
campos e recusa contratos mistos. Não confundir evidência declarada pelo
motor com atestação física do GPU durante toda a resposta. TTFT e tempo
total do pedido não incluem as consultas de telemetria; medir também o
percurso completo quando houver ensaio real. Métricas do modelo não
equivalem a aprendizagem dos pesos nem a rapidez do Morpheus.

## Replay no mesmo percurso, exclusivamente sintético

Cada sequência usa 24 casos artificiais de teste e o mesmo transporte
fictício. Não usa modelos, rede, GPU, respostas reais ou holdout privado.

| Cenário | Referência: pedidos / admitidos | Candidato: pedidos / admitidos |
|---|---:|---:|
| Controlo válido | 24 / 24 | 24 / 24 |
| Após 1.º pedido: CPU offload | 24 / 24 | 1 / 0 |
| Após 1.º pedido: digest diferente | 24 / 24 | 1 / 0 |
| Após 1.º pedido: contexto distinto | 24 / 24 | 1 / 0 |
| Após último pedido: modelo ausente | 24 / 24 | 24 / 23 |

4/4 cenários adversos não formam relatório completo no candidato, contra
0/4 no protocolo anterior. O controlo conserva 24/24. Dezoito estados
inválidos testados antes e após o pedido; estado, prefixo, contaminação
entre protocolos e adulteração de evidência testados. 45/45 testes de
referência e 55/55 do candidato, tanto em Linux (lease local, execução
directa, não scheduler GRID) como no ambiente suplementar isolado.
Nenhum teste de pesos ou inferência real foi executado; não há ganho
de latência ou precisão do modelo demonstrado.

Reprodução no directório `labs/model-eval`:

```sh
python -B -m unittest -q
python -B replay_gpu_residency.py
```

Próximo passo: quando houver margem e lease, validar o formato real do
snapshot após a primeira requisição e retomar a comparação Qwen/Llama
no conjunto congelado, sem misturar protocolos, sem promover modelos.
Se a telemetria não qualificar, manter o resultado pendente, não reduzir
os critérios. Sem alteração em produção, merge, treino ou aumento de versão.
