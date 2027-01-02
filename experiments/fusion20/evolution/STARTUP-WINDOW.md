# Medir o arranque uma só vez

Um único arranque pode gerar duas mensagens de disponibilidade. A soma das durações conta duas vezes parte do mesmo intervalo. A função `startup_ms` devolve a primeira duração publicada quando os inícios inferidos são coerentes. Devolve `None` perante ambiguidade. A ausência de registos também é inconclusiva.

## Contrato de entrada

O chamador deve isolar um pedido concluído com sucesso, confirmar a origem, a cobertura dos dois registos até à conclusão do pedido no motor e excluir trabalho concorrente ou relógios incompatíveis. A função recebe o tempo decorrido do pedido em milissegundos inteiros e uma sequência de triplos ordenados. Cada triplo inclui o instante relativo em milissegundos, o tipo e o valor.

- Um evento `start` com valor zero assinala a criação do servidor.
- Um ou dois eventos `ready` incluem a duração comunicada pelo servidor em milissegundos.
- Um evento `chat` com valor 200 indica o fim do pedido no motor.

Preservar eventos de conflito e rejeitar intervalos incompletos antes de invocar a função. Tempos indistinguíveis à resolução do relógio ficam sem classificação. A tolerância de 5 ms admite arredondamento a centésimos de segundo. Os dois inícios inferidos podem divergir até 10 ms. O limite experimental de 250 ms para o desfasamento entre o evento de criação e o início inferido restringe o diagnóstico. Estes limites requerem validação por versão e origem.

O resultado é uma atribuição temporal. Não identifica por si só a causa física, o tempo de geração ou a latência até ao primeiro token. Não existe acesso aos serviços, alterações ao vigilante ou recolha de conteúdo de pedidos.

## Reprodução local

Executar `python -B bench_startup_window.py` e `python -B -m unittest -q test_quarantine_signal test_watchdog_window test_router_status test_startup_window`. Repetir os testes com `-O`.

A comparação usa os mesmos 144 casos sintéticos para uma referência aditiva construída para este ensaio e para o candidato. Não pressupõe que a referência exista em produção.

| Método | Duração exata | Sobrecontagem | Acima do pedido |
|---|---:|---:|---:|
| Soma | 48 | 96 | 64 |
| Primeira duração verificada | 144 | 0 | 0 |

Os controlos negativos incluem um segundo arranque, outro pedido, erro HTTP, eventos incompletos, ordem impossível, divergência entre relógios e entradas inválidas. O ensaio não mede qualquer aceleração do modelo.
