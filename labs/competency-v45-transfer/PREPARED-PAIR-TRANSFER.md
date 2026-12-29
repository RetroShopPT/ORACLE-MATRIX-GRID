# Transferência de fixture sintética fixa (28-12-2026)

Continuação da preparação da PR #75. O piloto nativo anterior completou
apenas a referência antes do deadline. Antes de tentar outro par, deve
ser encerrado o histórico pendente; neste ciclo a aquisição do lease
worker foi recusada. Não repetimos a aquisição, nem alterámos o guard,
o limite temporal, a cadência ou a produção.

A pequena fixture sintética original tem dois braços com bytes idênticos:
seis recibos, um manifesto e dois pins, por braço. Este transporte
prepara somente uma cópia de cada blob; conserva o manifesto externo
com todos os 18 hashes e verifica a digest independente do bundle.
Apenas aceita a fixture original fixada (SHA-256 do manifesto
52fa4bd16e2a60adcdf1ad3cd416e38e84b9577fd0c5d80c731c3b7a10b8d587).
Rejeita caminhos não previstos, entradas em falta, dados incompatíveis,
ficheiros excessivos, alteração de hash e destinos existentes antes da
escrita. Não adota uma materialização interrompida. Relê o inventário
completo após escrever em novo staging. O guard e ambos os leases
continuam obrigatórios no percurso nativo, que não é substituído.

## Resultados reproduzíveis (x86_64 Linux isolado, Python 3.12.16)

```sh
python -m unittest -q test_prepared_pair_transfer test_prepared_native_pair
python bench_prepared_pair_transfer.py
```

130/130 testes totais da suite local, incluindo cinco novos testes e a
referência C11. Em 21 pares alternados, pins, tips, sumários e chamadas
guard nos dois braços permaneceram idênticos após transporte.
A mesma fixture e inventário foram utilizados na referência e candidata.

| Métrica | Referência duplicada | Candidata |
|---|---:|---:|
| Bytes do envelope JSON (manifesto externo comum excluído) | 12 462 | 6 211 |
| Blobs no envelope | 18 | 9 |
| Ficheiros materializados e relidos | 18 | 18 |
| P50 empacotar + materializar (ms) | 3,746 | 4,029 |

Redução de 50,16% no volume do envelope; **regressão de 0,283 ms**
na mediana local (aprox. 7,5%) devido a validações adicionais e
deduplicação. Não é uma alegação de ganho de latência. O envelope
tem só alguns KiB; usar esta preparação apenas para transferir a
fixture de ensaio imutável, não para o scanner de produção. Nenhuma
medição Windows, inferência, treino, melhoria de pesos ou clearance.
Próxima validação: reler os hashes e materializar num novo staging,
sob recursos reais; só medir o par se os leases autorizados forem
adquiridos. Primeiro recuperar as horas fechadas em falta.
