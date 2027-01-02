# NEBU · Leituras simultâneas do inventário local

Experiência isolada, sem ligação ao serviço. Hipótese para uma origem que
serializa pedidos de metadados: partilhar apenas a leitura em curso reduz
o número de chamadas à origem e o P95 de uma rajada.

## Contrato

Uma instância de InventoryReader por motor, identidade e âmbito de acesso
fixos. O fornecedor autorizado devolve o JSON já descodificado de uma
consulta local de inventário. Cabe ao transporte limitar tempo e bytes.
A instância só devolve pares imutáveis de nome e tamanho. A primeira
chamada após o fim da anterior volta a consultar a origem. Não há retenção
para pedidos futuros. Um consumidor que desiste não cancela a leitura nem
lança uma segunda consulta. Um fornecedor bloqueado continua a ocupar a
instância até regressar. O limite de espera dos consumidores não o interrompe.

Inventário vazio e indisponibilidade são resultados distintos. Nenhum
deles demonstra prontidão. Os dados não incluem permissões, modelos
residentes, RAM, reservas ou estado da inferência. Nunca partilhar estes
últimos sinais nem pedidos de geração por este mecanismo.

## Comparação reproduzível

Nesta pasta, executar com Python 3.12 e a biblioteca padrão.

```sh
python -B -m unittest test_inventory_flight
python -B bench_inventory_flight.py --direct-only
python -B bench_inventory_flight.py
```

O mesmo fornecedor sintético espera 5 ms dentro de um bloqueio no cenário
série e sem bloqueio no controlo paralelo. Ambos os percursos passam por
read_direct e verificam a mesma resposta. Cada percurso recebe 24 rajadas
de oito pedidos com barreira inicial. A ordem alterna em cada rajada.
Tempo individual da chamada em memória após a barreira, sem HTTP. Percentis
por posição arredondada para cima. Mediana de sete execuções emparelhadas
em Python 3.12.16, 192 pedidos por percurso e cenário em cada execução.

| Cenário | Percurso | Leituras | P50 ms | P95 ms | P99 ms |
| --- | --- | ---: | ---: | ---: | ---: |
| Série | Direto | 192 | 24,977 | 43,020 | 48,248 |
| Série | Partilhado | 24 | 5,357 | 8,001 | 10,033 |
| Paralelo | Direto | 192 | 5,176 | 7,080 | 9,454 |
| Paralelo | Partilhado | 24 | 5,314 | 7,552 | 19,303 |

A referência inicial antes da implementação deu P95 de 41,503 ms em
série e 5,824 ms em paralelo. Houve 24 a 26 leituras partilhadas em
série e 24 a 28 em paralelo. Um pedido que chega depois da publicação
precisa de leitura nova. No controlo paralelo o P95 piorou em cinco das
sete execuções. A amostra de cauda é pequena e sensível ao escalonamento.

**Decisão** — manter apenas em laboratório. A redução de leituras é
reproduzível neste ensaio. A latência depende da concorrência na origem.
Falta demonstrar contenção real e medir o percurso HTTP completo, com e
sem concorrência e com pedidos individuais. Sem conclusão sobre qualidade
dos modelos, geração ou causa de atrasos observados no serviço.
Para abandonar a experiência basta manter o leitor direto.

Nove testes novos passaram em 20 repetições adicionais. Na descoberta
da pasta, 77 de 78 testes passaram na base e 86 de 87 na candidata.
O mesmo teste test_evolution.Test.test_pairs requer translate45, ausente
na cópia isolada. Não foi substituído por uma simulação.

## Referências

- [Ollama, inventário](https://docs.ollama.com/api/tags)
- [Ollama, modelos em execução](https://docs.ollama.com/api/ps)
- [Princípio de supressão de chamadas simultâneas](https://pkg.go.dev/golang.org/x/sync/singleflight)
