# NEO · Capacidade por faixa de soma em ADD.B

30 de dezembro de 2026 · Laboratório · Referência `4353453ed0cbf5a6af5075e89f05d86da6190f0b`

O relatório de exposição da linhagem mostrava quantos pares sobravam
no total. Para consultar as quatro faixas era preciso executar em separado
o [diagnóstico de capacidade](CARRY-QUOTA.md). Com 123 pares distintos
de soma 256 já vistos, ainda sobram 32 773 pares no total, mas apenas
cinco nessa faixa. A quota hipotética de seis já não é possível.

O relatório conserva a contagem global e acrescenta
`carry_quota_known_lineage_all_splits`. O diagnóstico considera todos
os segmentos da linhagem conhecida. Não atesta a origem independente,
a cobertura das restantes fontes ou a admissibilidade para avaliação.
Nenhuma política ativa foi alterada.

## Método e verificação

Para dois bytes ordenados por valor, há 16 384 pares com soma inferior
a 255, 128 com soma 255, 128 com soma 256 e 16 256 acima de 256.
A função começa com estas capacidades e desconta a primeira ocorrência
de cada par. Dois bits por par distinguem as ordens originais. A posição
para o menor byte a e o maior b é b × (b + 1) / 2 + a. A tabela ocupa
8 224 bytes de dados e só é criada ao encontrar um par válido.

O teste compara as quatro contagens de cada faixa com uma enumeração
independente por conjuntos, incluindo as 65 536 entradas ordenadas,
inversões tardias e duplicados. O ensaio de linhagem cobre as somas
255 e 256 com seis, cinco e zero pares disponíveis. Os seis casos
falhavam por ausência do campo integrado e passaram com a alteração.
A bateria passou de 192/192 para 198/198 com quatro referências C compiladas.

## Comparação com os mesmos dados sintéticos

Linux isolado, Python 3.12.16. Duas repetições de aquecimento por versão
e 100 medições alternadas. P50 é a mediana, P95 e P99 são as posições
95 e 99 na série ordenada. O pico é a mediana de três medições separadas
com tracemalloc, excluindo a criação das entradas. Os relatórios de
capacidade coincidiram campo a campo.

| Entradas / pares distintos | P50 em ms | P95 em ms | P99 em ms | Pico Python em bytes |
|---|---:|---:|---:|---:|
| 0 / 0 | 24,16 → 0,011 | 44,84 → 0,019 | 48,15 → 0,423 | 4 536 → 2 048 |
| 8 192 / 256 | 27,73 → 9,01 | 35,25 → 12,47 | 36,48 → 16,79 | 49 728 → 10 729 |
| 8 192 / 8 192 | 38,02 → 12,73 | 54,01 → 18,99 | 108,23 → 20,80 | 1 970 900 → 10 853 |
| 32 896 / 32 896 | 73,63 → 44,87 | 87,87 → 57,74 | 112,40 → 65,02 | 7 883 832 → 11 269 |

A primeira implementação com uma linha por byte maior aumentou o pico
de 49 728 para 52 032 bytes no caso repetido. Foi descartada.
A tabela compacta ainda pode custar mais do que conjuntos muito pequenos.

Para obter o mesmo relatório completo de cinco gerações sintéticas, a
referência combina exposição e cálculo separado das quotas. A candidata
faz o cálculo integrado. P50 de 26,47 para 2,41 ms, P95 de 31,66 para
4,57 ms e P99 de 43,03 para 6,01 ms. Este ensaio inclui a verificação
da linhagem simulada. Não mede o chat, a precisão dos modelos ou o GRID.

## Reprodução

Na pasta deste laboratório, usar apenas uma cópia local de confiança
da pasta na revisão de referência. Os comandos importam código dessa cópia.

```sh
python3 -B -m unittest test_carry_distribution test_carry_quota test_diagnostic_exposure
PYTHONHASHSEED=0 python3 -B bench_carry_distribution.py ../baseline
PYTHONHASHSEED=0 python3 -B bench_carry_lineage.py ../baseline
```

Para recuar, repor os dois módulos da revisão de referência na cópia
experimental. Antes de qualquer uso real, confirmar a origem e a separação
das fontes e comparar os dois relatórios sob reserva autorizada.
