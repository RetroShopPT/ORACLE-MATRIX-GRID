# Avaliador local — falhas HTTP reais em loopback (22/12/2026)

Continuação da hipótese de transporte da PR #28, referência
`a9abc8fe6d59d75597331c43f9028e62d74f50d6`. O ensaio anterior usava
mocks. Um servidor HTTP descartável, exclusivamente em loopback, demonstrou
que uma resposta chunked interrompida a meio do corpo pode levantar
`http.client.IncompleteRead`, que não era normalizada para
`ProbeInterrupted`. O pedido não era repetido, mas o chamador não recebia
o identificador e a classe estruturada de interrupção.

A alteração inclui `HTTPException` nas exceções de transporte,
preservando a distinção entre precisão do modelo e falha do percurso.
Não altera timeout, protocolo de checkpoint, gestão do lease, gates,
routing ou modelos. Não guarda mensagens ou corpos de erros.

## Mesmo percurso: HTTP local, 24 casos sintéticos distintos do holdout

Falha injetada no quarto pedido:

| Falha | Referência | Candidato | Pedidos / prefixo confirmado |
|---|---|---|---:|
| Chunk truncado | IncompleteRead não normalizado | ProbeInterrupted: IncompleteRead | 4 / 3 |
| HTTP 503 | ProbeInterrupted: HTTPError | ProbeInterrupted: HTTPError | 4 / 3 |
| Corpo sem terminal | ProbeInterrupted: MissingTerminal | ProbeInterrupted: MissingTerminal | 4 / 3 |

Não há novo pedido nem score emitido em nenhum destes casos. A referência
já preservava o prefixo; a melhoria é a classificação uniforme do erro.
Os testes são regressões de transporte, não uma medição de inferência,
treino, precisão nem latência no Morpheus.

Referência: 2/3 testes HTTP aprovados. Candidato: 3/3, com os 17 testes
unitários anteriores, 15 grupos de asserções do probe e 8 do comparador.
Validados no ambiente independente e no Linux com setup/worker locks,
heartbeat recente, capacidade e CUPS ativo; execução direta, não job
despachado pelo GRID. Windows: teste adiado por lock indisponível e
concorrência de GPU; Mac em bateria. Nenhum serviço persistente iniciado.

Próximo passo: medir o holdout congelado Qwen/Llama no mesmo motor sob
lease e margem de recursos, sem substituir modelos. O teste HTTP não
determina a causa do timeout do Llama.
