# Revisão de indisponibilidade do router

O campo HTTP 200 confirma a resposta ao pedido de saúde. O corpo pode indicar `ollama_unavailable`. O diagnóstico anterior reconhecia apenas dois estados `unavailable` seguidos. Perdia assim pares de falhas explícitas do motor e pares mistos.

A função `review` sinaliza o canal `router` se cada uma de duas observações adjacentes indicar `unavailable` ou `ollama_unavailable`. Um estado desconhecido, uma lacuna ou uma observação pronta interrompem o par. Uma falha de transporte sem classificação não deve ser convertida num estado explícito pelo chamador. A idade e os intervalos continuam sujeitos às verificações existentes. A revisão não estabelece duração contínua, causa, disponibilidade efetiva, titularidade nem permissão de intervenção.

## Reprodução

Na pasta do ensaio, executar `python -B bench_router_status.py` e `python -B -m unittest -q test_quarantine_signal test_watchdog_window test_router_status`. Repetir os testes com `-O`. Para a referência, usar o mesmo ensaio com `watchdog_window.py` da revisão anterior.

Os 1 600 pares sintéticos cruzam quatro estados de reserva, cinco resultados do router e dois estados de integração em cada observação. O mesmo conjunto contém 256 pares positivos e 1 344 controlos.

| Avaliador | Pares detetados | Omissões | Falsos alertas |
|---|---:|---:|---:|
| Referência | 64 | 192 | 0 |
| Candidato | 256 | 0 | 0 |

Os sinais de quarentena e integração coincidiram com a referência independente em todos os pares. Estes números medem a cobertura da regra em dados sintéticos. A alteração experimental não executa pedidos, não altera o vigilante e não mede a recuperação do serviço.
