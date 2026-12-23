# Scheduler: preservação do cancelamento antes da execução

## Hipótese

No scheduler POSIX público, a selecção do trabalho e a transição para
`running` não ocorrem na mesma operação. A fase `commands()` pode demorar
enquanto valida um checkout. O comando independente `cancel` aceita um
trabalho ainda `queued`. Antes da correção, o UPDATE de arranque não verifica
o estado, podendo ressuscitar um trabalho já cancelado com sucesso.

A transição candidata usa `WHERE id=? AND status='queued'` e exige
`rowcount == 1` antes de qualquer subprocesso ou abertura de log de execução.
Um estado entretanto alterado resulta em `deferred`; o estado persistido
permanece intacto. A autorização, allowlist, lock, verificações de recursos,
política de dependências e rejeição de cancelamento após o arranque são
preservadas. Não há migração SQLite ou novas automações.

## Ensaio e comparação

Referência: `b9d276ba7cf6eab358b9d25c107c5839c7dc39be`, scheduler.py
SHA-256 `005db940adfe41e56e9313ab2ffa4d4162645a034da42c1eddffa28daa0ee3fe`.
Linux x86_64 isolado (não o nó de produção), Python 3.12.16, SQLite 3.55.0.
Em cada caso, BD temporária e conexão SQLite independente, comando real
`cancel` do scheduler, intercalado deterministamente na fronteira de
planeamento. O comando planeado é substituído apenas no teste por uma
receita sintética que escreve um marcador; `run_next` e `bounded_run`
são reais. Sem serviços, rede ou modelos.

| Cenário | Referência | Candidata |
|---|---:|---:|
| Testes scheduler originais | 8/8 | 8/8 |
| Novos testes | 2/3 | 3/3 |
| GRID agent regressões (sem alteração) | 18/18 | 18/18 |
| Cancelado, arranques indevidos (30 pares) | 30/30 | 0/30 |
| Cancelado, arranques indevidos (60 pares, repetição) | 60/60 | 0/60 |
| Normal, exatamente uma execução (30 + 60 pares) | 90/90 | 90/90 |
| Cancelamento após claim (teste) | rejeitado | rejeitado |

Latência em ms, percurso `exercise()` completo, inclui SQLite temporário,
criação/limpeza e subprocesso sintético quando aplicável. Ordem AB/BA
alternada; P50 mediana e P95 nearest-rank:

| Grupo | Referência P50/P95 | Candidata P50/P95 |
|---|---:|---:|
| Cancelado 30 pares | 39,282 / 60,855 | 4,585 / 7,600 |
| Normal 30 pares | 51,908 / 137,081 | 49,305 / 173,298 |
| Cancelado 60 pares | 51,103 / 65,814 | 4,873 / 7,706 |
| Normal 60 pares | 48,589 / 59,198 | 48,307 / 58,906 |

A redução no percurso cancelado decorre de **não executar o trabalho**.
O P95 normal foi variável (primeira série pior, segunda praticamente igual);
não demonstrámos uma aceleração normal nem uma regressão consistente.

Reprodução: em duas cópias isoladas `baseline/` e `candidate/` do
repositório (referência acima e PR), colocar o mesmo
`test_scheduler_claim.py` em ambas. Executar
`python -B -m unittest -v test_scheduler test_scheduler_claim` em cada uma;
a referência deve falhar apenas no contraexemplo de cancelamento antes do
claim. Alocar `benchmark_claim.py` junto aos dois diretórios e executar
`python -B benchmark_claim.py`. Para a segunda série:
`python -B -c 'import json,benchmark_claim; print(json.dumps(benchmark_claim.measure(60),indent=2))'`.

## Conhecimento verificável

- Uma leitura seguida de atualização incondicional não é uma transição
  atómica de estado quando outra conexão pode escrever entre elas.
- Contraexemplo: a interface confirma `cancelled`, depois o worker
  sobrescreve `running`, executa e termina `succeeded`.
- Prever condição do estado e verificar linhas modificadas expressa
  ownership da transição no mesmo comando. Zero linhas não é autorização
  para executar.
- Exercício: reproduzir uma interleaving de cancelamento durante a
  preparação, confirmar que nenhum efeito (marcador ou log) é produzido.
  Variante: cancelamento depois do claim deve continuar rejeitado; sem
  cancelamento, confirmar execução única e estado terminal.
- Este teste não demonstra idempotência de efeitos externos, recuperação
  após reboot, segurança de todos os interleavings ou funcionamento de
  workers remotos. Não houve treino ou ganho de pesos.

Apenas código e testes experimentais, sem instalação. O scheduler público
é POSIX (fcntl); não se conclui que o coordenador Windows de cinco minutos
use este percurso. Validação nativa macOS fica pendente de margem e lease;
não usar o Linux de produção com armazenamento degradado para este ensaio.
