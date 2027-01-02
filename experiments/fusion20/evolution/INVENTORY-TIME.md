# Tempo ocupado por pedidos de inventário

A soma das durações mede trabalho acumulado. Para saber quanto tempo houve pelo menos um pedido em curso, mede-se a união dos intervalos. Dois pedidos de 5 s que terminam ao mesmo tempo ocupam 5 s em conjunto. Dois pedidos consecutivos de 5 s ocupam 10 s e não se sobrepõem.

A função `inventory_time.bounds` recebe pares de fim e duração em milissegundos inteiros, no mesmo relógio. O chamador deve selecionar eventos concluídos, verificar a proveniência e fornecer os erros máximos absolutos dos dois campos. É preciso distinguir repetições de registo de pedidos distintos. Se não for possível, comparar os dois cenários e assinalar a ambiguidade. Não incluir identificadores, mensagens ou dados de utilizadores.

Para cada intervalo semiaberto, o núcleo vai do último início possível ao primeiro fim possível. Se esta ordem se inverter, o núcleo fica vazio. A envolvente vai do primeiro início possível ao último fim possível. Um varrimento dos extremos de cada conjunto soma o tempo com pelo menos um pedido e, separadamente, com pelo menos dois. Os limites podem ser conservadores. A complexidade é O(n log n) em tempo e O(n) em espaço.

A saída devolve os limites inferior e superior para cada medida. Só descreve os pedidos fornecidos. Um registo em falta, uma interrupção do relógio ou uma duração sem margem de erro conhecida impede concluir que se observou todo o período. Mesmo que todos os pedidos acabem em erro, o tempo em curso não mede a indisponibilidade do serviço, nem permite atribuir uma causa ou decidir uma recuperação.

## Validação isolada

Executar no diretório deste ficheiro, com Python 3 e sem dependências externas.

```sh
python -B bench_inventory_time.py
python -B -m unittest -q test_quarantine_signal test_watchdog_window test_router_status test_startup_window test_inventory_time
python -B -O -m unittest -q test_quarantine_signal test_watchdog_window test_router_status test_startup_window test_inventory_time
```

Uma referência independente enumera os milissegundos ocupados pelos 1 296 pares ordenados de intervalos possíveis numa janela de 8 ms. A soma coincidiu com o tempo de união em 420 pares. O varrimento acertou a união e a sobreposição nos 1 296 pares. Outros 1 539 cenários verificam os limites com incerteza de 1 ms em cada campo. Estes ensaios medem a exatidão do diagnóstico em casos sintéticos. Não avaliam a velocidade de inferência nem os pesos do modelo.
