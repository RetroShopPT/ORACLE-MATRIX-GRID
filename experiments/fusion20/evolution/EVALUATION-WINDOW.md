# Janela cooperativa de avaliação — experiência isolada

**Estado: proposta; não instalada; sem autorização para alteração operacional.**
O módulo é puro, sem I/O, ligação ao coordenador, despacho, treino ou alteração de
locks. Parte da hipótese de que um lote em curso pode terminar naturalmente,
mas novas admissões sucessivas podem impedir a avaliação de adquirir o lease.

## Contrato proposto

- Apenas um pedido explícito, de uso único, emitido pelo coordenador existente
  após um adiamento; esperar pela próxima oportunidade já agendada.
- Pedido delimitado à mesma época monotónica de arranque, alvo até 300 s após
  emissão, tolerância de 5 s; não renovar automaticamente.
- Verificação de admissão dentro do **mesmo lease exclusivo já autorizado**,
  imediatamente antes de começar um lote novo. Nunca interromper lotes,
  retirar/recriar locks, ou esperar mantendo o lease. Ausência, expiração,
  cancelamento, consumo ou época inválida não reserva recursos.
- Avaliação exige lease real e todas as proteções atuais; pedido não é lease.
  A prioridade interativa e pausas vencem sempre. O código não implementa
  propriedade, persistência atómica, autenticação do emissor ou cancelamento
  durável: são pré-requisitos para qualquer integração real.
- Sem mudança a cadências, gates, modelos, tarefas, fila ou políticas ativas.
  A implementação operacional exigiria revisão de todos os consumidores do
  lease, piloto autorizado, limite de uma avaliação e rollback de código
  comprovado. Se um lote ultrapassar a janela, aceitar o adiamento normal.

## Comparação reproduzível

Python 3.12.16; ambiente isolado POSIX, sem GPU nem modelos. Simulação de 20 min
por cenário, 60 fases, 10 durações fixas (29–599 s), um ou dois treinadores,
tentativas a cada 60 s, avaliação aos 300 e 600 s (30 s de duração); treinador
vence empates. Mesmas chegadas, durações e lease não-preemptivo nos dois braços.
Só uma janela após a primeira avaliação falhada. Não é uma distribuição real
de durações nem replay de ownership.

```sh
python -B bench_evaluation_window.py
python -B -m unittest -v test_evaluation_window
```

| Medida no subconjunto com primeiro adiamento | Admissão sem janela | Janela cooperativa |
|---|---:|---:|
| Cenários emparelhados (dos 1 200) | 1 132 | 1 132 |
| Avaliação concluída no próximo slot (início + duração fixa) | 127 (11,2%) | 1 018 (89,9%) |
| Lotes concluídos no horizonte | 8 944 | 6 822 |
| Divergências face à referência de eventos | 0 | 0 |

Custo observado no modelo: 2 122 lotes a menos (-23,7%); até 10 admissões
adiadas por pedido com dois treinadores. 114 cenários continuam sem completar
a avaliação na oportunidade pretendida, incluindo lotes longos. Não
extrapolar percentagens para produção: o ganho demonstra apenas a hipótese
em staging, nunca aprendizagem, latência Morpheus ou velocidade de hardware.

Os seis grupos novos verificam limites, cancelamento, época, pausa, consumo,
2 400 execuções comparadas com referência independente por eventos e um
subprocesso POSIX que perde o lock ao terminar (inode temporário preservado).
A suite anterior tem 31/32 grupos aprovados; ausente referência
`translate45` em ambos os braços. Candidato 37/38 (mesmo erro), sem regressão
adicional observada. O teste POSIX não qualifica o locking Windows. Sem
benchmark nativo, sem alteração de produção. O piloto não deve ser autorizado
automaticamente com base nestes números.
