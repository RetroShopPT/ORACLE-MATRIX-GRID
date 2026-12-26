# Diagnóstico retrospectivo de contenção — 26/12/2026

A avaliação independente V45 reutilizou os mesmos 68 casos, sem novo treino. Os 15 testes anteriores passaram, mas o preflight real adiou a inferência por falta de margem de GPU. Não houve tentativa de ultrapassar o gate nem aquisição de lease nesta execução.

## Evidência e hipótese única
- 36 ciclos observados em três horas fechadas: 34 recusas por lock, 1 verificação de prática e 1 auditoria de candidato que não precisa do percurso de lock do worker. Sem lacunas. O código local demonstra que a preparação/auditoria de prática concorre pelo lock partilhado com os treinos; as observações não identificam individualmente o detentor de cada lease.
- Replay de 112 relatórios completos (74 antes do corte de calibração), sem relatórios inválidos no escopo. Intervalos inferidos de timestamp de relatório menos duração medida; incluem preparação e treino, mas terminam antes de terminar o processo, libertar GPU ou lock. Faltam outros workloads, falhas e telemetria exata de locks. Não são janelas de disponibilidade verificadas.
- Calibração 23:00–01:00 UTC, holdout cronológico 01:00–02:00 UTC. Selecionada uma única deslocação de 60 s dentre 0/10/20/30/40/50/60 s, exclusivamente na calibração, padding de 2 s. Não alterar o intervalo de 5 minutos ou criar uma tarefa adicional.
- Calibração: 23/23 observações em intervalos inferidos, contra 1/23 no candidato. Holdout: 12/12 contra 3/12 (75% menos sobreposições inferidas); com padding de 0 s, 12→3, e de 5 s, 12→4. As 11 recusas efetivas do holdout estavam todas nesses intervalos; uma verificação de prática também coincide no proxy. Nenhuma garantia de aquisição ou aumento de throughput.
- Testes: 8/8 em Windows e 8/8 em ambiente independente x86_64, incluindo exclusão dos relatórios futuros na seleção do offset, limites de slot, união de intervalos, separação temporal e empate conservador.

## Proposta não aplicada
Avaliar, com autorização explícita, um piloto temporário de fase +60 s na tarefa existente (mesma cadência, mesmos locks, gates, prioridade interativa e IgnoreNew). Antes de aplicar, guardar configuração original e validar que o trigger permite a alteração; rollback para o trigger original. Medir num período comparável 12 slots, aquisição/falha efetivas, duração, tarefas concluídas, regressões de resposta e treino. Abortar perante interferência, regressão, sobreposição ou falta de permissão. O replay não autoriza qualquer alteração. Nenhum modelo promovido, treino novo ou melhoria de qualidade/latência alegados.
