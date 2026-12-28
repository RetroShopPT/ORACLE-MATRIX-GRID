# Qualificação: recuperar primeiro a hora mais antiga

Hipótese experimental: limitar cada reconstrução a uma hora fechada
pode permitir progresso sob um prazo por lease, sem mudar o scanner.
Esta hipótese **não reduz a leitura integral** do inventário e não deve
ser usada como otimização automática.

## Percurso e reprodução

São usados os módulos da PR #59, commit
`abfadc0ecf77e41d17cde7eaf686ed26fb72657a`, com SHA-256 fixados
no benchmark, e o fixture original sintético de 1 024 relatórios da
suite de recuperação (horas fictícias, mtimes restaurados). Sem
modelos, dados reais, files de treino ou processos GRID.

```sh
python -B -m unittest -q test_hourly_oldest_first test_hourly_membership
python -B bench_hourly_oldest_first.py --rounds 15
```

29 testes aprovados, incluindo seis novos. 15 pares alternados por
cenário, agregação e cobertura completas, igualdade integral de todos
os resultados e hashes esperados. As contagens de leitura registam
chamadas reais às primitivas de leitura, não I/O físico no disco.

| Horas | P50 até primeiro retorno: lote / uma a uma (ms) | P95 (ms) | Leituras até primeiro retorno | P50 até todos os retornos: lote / uma a uma (ms) | P95 (ms) | Leituras totais |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 70,744 / 66,861 | 106,775 / 88,636 | 1024 / 1024 | 70,745 / 196,848 | 106,776 / 246,993 | 1024 / 3072 |
| 4 | 83,943 / 81,138 | 127,332 / 114,751 | 1024 / 1024 | 83,944 / 323,540 | 127,334 / 393,769 | 1024 / 4096 |

As duas abordagens devolvem as mesmas 192/256 pertenças de relatórios
nos respectivos cenários. No entanto, o primeiro retorno de uma hora
continua a ler os 1 024 relatórios. Completar quatro horas desta forma
multiplica as leituras por quatro, com mediana de 3,85×. Além disso,
a validação de campos semânticos das horas não selecionadas não é
uma avaliação dessas horas; JSON/timestamps inválidos fora da janela
continuam a abortar a leitura. Os testes fixam estas distinções,
preservam fontes originais e incluem horas vazias.

## Decisão

Rejeitar a divisão automática por hora como melhoria de desempenho.
Permanece possível qualificar uma recuperação parcial sob guard/prazo
autorizado, mas o ensaio sintético não demonstra que o lease real seja
adquirido nem que uma hora possa ser publicada no prazo. O próximo
passo é validar o percurso de leitura partilhada com cancelamento
cooperativo (PR #68) e publicação parcial recuperável (PR #69) sob
os gates existentes, sem repetir candidatos que não resolvem o problema
de acesso. Não reduzir as verificações de identidade, bytes, timestamps,
membros do diretório ou pins para obter velocidade. Os resultados
medem o retorno do scanner, não publicação, latência MORPHEUS,
aprendizagem NEO, nem tempo nativo Windows. Nenhuma ativação, mudança
de versão ou de política de produção.
