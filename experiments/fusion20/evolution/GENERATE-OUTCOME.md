# Cancelamento durante a preparação do motor

Hipótese de diagnóstico para um pedido de geração isolado. O erro do cliente por tempo excedido pode coincidir tanto com o fecho durante o carregamento como com uma indicação de prontidão anterior a um erro HTTP. Uma regra que suprima a segunda tentativa em ambos os casos pode também suprimir correções válidas.

## Contrato de leitura

`classify` recebe eventos normalizados por um leitor de confiança, em milissegundos inteiros desde uma origem comum, e o estado HTTP do mesmo pedido. Só passar `complete=True` e `isolated=True` depois de verificar cobertura, identidade do pedido, relógio e processo. Rejeitar eventos em falta, concorrência ambígua, mudanças de relógio ou empates. Uma associação apenas temporal admite exploração offline e não autoriza decisões sobre pedidos reais. Não misturar o segundo arranque com o primeiro. Nunca incluir textos dos pedidos, valores de configuração ou linhas de registo na entrada.

Mapeamento revisto em Ollama v0.40.23, em [llama_server.go](https://github.com/ollama/ollama/blob/v0.40.23/llm/llama_server.go#L1410) e [sched.go](https://github.com/ollama/ollama/blob/v0.40.23/server/sched.go#L704).

- `start` é o anúncio de arranque. Pode seguir-se um `waiting_error` transitório. `loading` marca a primeira indicação de carregamento.
- `closed` regista o fecho antes de o servidor concluir a carga. `failed` é a falha no agendador. Em conjunto com HTTP 499, conservar só o intervalo entre `loading` e `closed`. A duração necessária para atingir prontidão fica desconhecida.
- Uma ou duas indicações `ready` seguidas de HTTP 200 ou 500 permitem medir até à primeira prontidão. O tempo desde o anúncio pode diferir do tempo interno do motor. HTTP 200 exige validação independente do resultado.
- `None` indica evidência insuficiente ou contraditória. Nenhuma saída recomenda alterar limites, repetir um pedido ou intervir num serviço.

## Comparação reproduzível

Executar `python -B bench_generate_outcome.py` e `python -B -m unittest -q`. As 144 sequências de controlo preservam os mesmos tempos de carregamento do analisador anterior de pedidos concluídos, com projeção do evento final para o respetivo formato. A nova função distingue ainda 144 fechos durante a carga e 144 erros após a prontidão. Os 432 resultados correspondem à construção sintética. Os testes cobrem ambiguidades e erros de formato à parte.

Para avaliar uma alteração das tentativas, contar separadamente as correções posteriores que passaram a validação, as respostas recuperadas da memória e os processos que acabaram em falha. Uma tentativa bem sucedida dentro de um processo falhado não equivale a uma conclusão. Uma repetição histórica não estima o que teria acontecido com um limite diferente. Não há alteração do serviço, da política de repetição ou da prioridade interativa.
