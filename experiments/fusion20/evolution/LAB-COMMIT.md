# Gravação por entrega no laboratório

Hipótese de 31/12/2026. Uma base temporária com WAL pode reduzir o
tempo de gravação por resultado em relação a DELETE. Manter FULL nos
dois casos, uma transação por entrega e a confirmação após o commit.
Apenas uma ligação de escrita, sem anexos ou partilhas de rede.
O ensaio cria as próprias bases e não aceita caminhos externos.

Em Python 3.12.16 com SQLite 3.55.0, num executor Linux isolado, correr
na pasta deste ficheiro com uma diretoria temporária local.

```
mkdir scratchdb
export TMPDIR="$PWD/scratchdb"
df -T "$TMPDIR"
python -B -m unittest discover
python -B bench_lab_commit.py
```

Por modo, duas rondas de aquecimento e 34 lotes medidos em ordem
alternada. Cada dimensão de 8 a 24 aparece duas vezes, uma em cada
ordem. São 544 inserções e 34 repetições por modo. O tempo por lote
inclui criação, configuração, gravações, duplicado, validação, fecho e
limpeza. A medição individual cobre apenas inserções novas. P95 pelo
posto superior. Primeira execução em milissegundos sobre ext4 virtualizado.

| Âmbito | DELETE P50 | DELETE P95 | WAL P50 | WAL P95 |
|---|---:|---:|---:|---:|
| Lote | 66,3321 | 132,5260 | 37,8824 | 84,0480 |
| Inserção | 3,3882 | 8,3206 | 1,4190 | 4,1329 |

Em mais duas execuções, as medianas por lote passaram de 72,4991 para
41,3620 e de 78,0564 para 39,1247 ms. O ensaio preliminar em tmpfs
passou de 0,7089 para 0,4806 ms na primeira ronda e fica separado
por usar memória volátil. Os 91 testes anteriores e cinco
novos passaram. A leitura independente viu as linhas já confirmadas.
Ao interromper o escritor antes da confirmação da entrega e com uma
segunda transação em curso, sobreviveu só a primeira linha. O reenvio
foi reconhecido e a segunda linha pôde ser gravada uma vez.

A interrupção simulada abrange um processo. Não testa perda de energia.
A cache e o armazenamento virtual limitam a comparação entre máquinas.
O ensaio não inclui rede, broker, expiração ou espera de redelivery.
Um timeout observado durante a confirmação não identifica a etapa que
esgotou o prazo. Não aplicar WAL à fila ou ao arquivo. Antes de integrar
no laboratório, comparar no nó de destino, com a mesma carga e os mesmos
prazos, verificar rejeição de duplicados e limpeza dos ficheiros auxiliares.
Para recuar, descartar apenas o ensaio e manter o laboratório inalterado.

Referência sobre [sincronização SQLite](https://sqlite.org/pragma.html#pragma_synchronous).
