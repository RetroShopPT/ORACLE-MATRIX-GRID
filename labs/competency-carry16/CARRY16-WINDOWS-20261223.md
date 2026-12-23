# NEO / NEBU — qualificação real no Windows do carry-out de 16 bits (23/12/2026)

Continuação da única hipótese documentada em CARRY16-20261222.md, no commit
941cd706fcd28d01aaf9929efd8d41c11a366d2e. NEO e NEBU são as novas designações
de comunicação do motor OLIE e da integração Oracle Fusion; não há migração
de APIs, ficheiros, serviços, tarefas, versões ou checkpoints.

## Método e resultado

WINDOWS-01: lease existente obtido após 49,703 s (67 tentativas não bloqueantes,
sem retenção do lock enquanto aguardava). Gate de recursos e prioridade
interativa revalidado antes de cada lote. Código em staging, sem alterar a
instalação em produção. Percurso real local `fusion20.batch`, configuração
`workers=1`, mesmas entradas, baseline `trace_tool.resolve`, candidato
`carry16.wrap_lookup(trace_tool.resolve)`. Não houve invocação de modelo.

Holdout congelado evaluation-only: 24 casos sintéticos distintos por chave
projetada, 6 por bin de carry e bits altos do segundo operando. Excluídos
casos com a mesma chave comutativa (palavras baixas e carry-in) e duplicações
textuais dos bancos V42 auditados (60 000 linhas; 6 000 operações carry
reconhecidas e distintas), 60 linhas de prática e 166 prompts de ficheiros
de avaliação encontrados (4 operações carry reconhecidas). Sobreposição
projetada e exata: 0 no conjunto de fontes explicitamente inventariado.
Isto não comprova deduplicação contra toda a história de todos os modelos.
As 24 etiquetas foram confirmadas com compilador C de referência.
SHA256 do holdout local: e398cb8074e366c0fca545c7c0f3d8c1ebc903385ff7723cb8e353858ad8db1a.
Não publicar linhas, seed ou manifestos locais; nenhuma admissão a treino.

| Percurso (12 lotes intercalados, 24 perguntas/lote) | Corretas | Por resolver | P50 lote (ms) | P95 lote (ms) | P99 lote (ms) |
|---|---:|---:|---:|---:|---:|
| Baseline | 0/24 | 24 | 25,14790 | 26,85220 | 26,85220 |
| Wrapper opt-in | 24/24 | 0 | 23,21615 | 32,42610 | 32,42610 |

5 controlos de fallback preservados e 2 recusas de admissão verificadas;
zero erros ou adiamentos durante o ensaio. 288 avaliações repetidas por
percurso, não 288 exemplos independentes. Execução sob lease, incluindo
preparação e controlos: 8,234 s. O P50 desceu mas o P95 aumentou; 12 amostras
e completude diferente não sustentam ganho de latência de resposta equivalente.
Isto mede o batch determinístico real em staging no Windows, **não** o
percurso Morpheus end-to-end/TTFT, nem aprendizagem dos pesos. Não recomendar
mudança automática de routing.

## Validação independente e limites

LINUX-01: sob leases existentes de setup e worker, os mesmos 24 operandos
sintéticos de avaliação (sem prompts/seed/manifestos) foram revalidados com
referência C bit-a-bit e fórmula independente via divmod: 24/24 em ambas.
68 ms incluindo compilação/execução local (0,068 s reportado).
CUPS ativo antes/depois, heartbeat 0,77 s, memória disponível 5 823 916 KiB,
temperatura máxima 47 °C. Este é um ensaio direto, não um job expedido pelo
GRID; réplica do holdout não conta como novos exemplos. Não são comparáveis
os tempos do compilador Linux e do batch NEBU Windows.

MacBook Pro: bateria e atividade interativa; sem execução. O laboratório
NATS loopback recuperou após 3 TimeoutError consecutivos: observados 8
slots naturais consecutivos com pass e pending=0 até às 00h05 UTC; não é
prova da recuperação de um serviço de produção nem do despacho por nó.

A remediação da competência de aprendizagem V42 permanece pending_evaluation:
resolvida a cobertura exata em staging no âmbito testado, não demonstrada
melhoria do modelo isolado. Próximo ciclo elegível: Llama 3.1 8B vs Qwen no
holdout fixado e com recursos/lease, sem repetir answer-only. Se for proposta
uma alteração de routing ou estratégia ativa, apresentar evidência comparável
e rollback e obter aprovação expressa antes de aplicar. Sem promoção, merge,
alteração de política, versão, produção ou novo coordenador.
