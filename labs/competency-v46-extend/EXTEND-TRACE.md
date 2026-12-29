# Diagnóstico verificável de tradução ADDX/SUBX — primeira divergência

Extensão experimental da PR #78 (pai `b30e32f31b4de9726c8ed6d00587e15f23ae06e3`).
Aplicável apenas a sequências de 1–32 instruções de registo ADDX/SUBX B/W/L
M68000. Não é um desassemblador, tradutor geral, execução ARM64 nativa ou
alteração ao Morpheus. O modelo de lowering produz uma sequência de estados;
o verificador compara cada estado com a semântica direta. Registos D0–D7
inteiros de 32 bits e flags XNZVC binárias são validados sem coerção.
Os operandos são lidos do mesmo pré-estado, mesmo se src=dst; o destino
preserva bits superiores em B/W. X e Z anterior alimentam a instrução
seguinte. O diagnóstico indica índice zero-based da **primeira** divergência
e os campos errados. Não executa código proposto, não aceita memória,
saltos, outras instruções, formatos ambíguos, estados incompletos ou
operandos inválidos.

Exemplo pedagógico: D0=0, D1=1, X=0, Z=1; ADDX.B D1,D0 seguido de
SUBX.B D1,D0. Uma flag N incorreta no primeiro estado não altera o
resultado da instrução seguinte, que volta a calcular N. O estado final
pode ser igual e, ainda assim, a tradução não ser equivalente em todos os
limites de instrução. Outro caso: ADDX.B 0xff+0+X=1 preserva os 24 bits
superiores de Dn, produz byte zero e X=C=1; o Z acumulado depende de Z
anterior. O NEO deve justificar cada passo, e o verificador deve rejeitar
o primeiro campo divergente, sem inferir aprendizagem pelos acertos da
ferramenta.

## Referência, benchmark e regressões

Referência diagnóstica `final_only`: mesma validação estrutural e
semântica direta, mas verifica apenas o estado final. **Não** é o
driver de produção. Candidata `verify_trace`: verifica cada pós-estado.
512 programas originais sintéticos, cada um com quatro variantes
(correta; erro intermédio; erro final; ambos), 2048 casos, 1536 com
falha injetada. Os mesmos inputs e propostas para ambos os braços, 15
rondas alternadas. SHA-256 dos casos:
`e29065d37c124051774c7988817d5e6a83d6299c1a9097d31f7036b26a53c08b`.

| Métrica | Só estado final | Primeiro desvio |
|---|---:|---:|
| Classificação correta | 1536/2048 | 2048/2048 |
| Aceitações inválidas | 512 | 0 |
| Rejeições inválidas | 0 | 0 |
| Primeira divergência localizada | 0/1536 | 1536/1536 |
| P50 / P95 lote (ms) | 54,028 / 67,341 | 60,034 / 74,294 |

Python 3.12.16 Linux x86_64 isolado: maior custo de validação, não ganho
de latência. Falhas injetadas no trace não representam erros efetivamente
medidos num modelo. O teste de reconvergência injeta N incorreto e
continua realmente a sequência a partir desse estado. Não contar
variantes ou repetições como exemplos de treino.

Validação independente C bit-serial: 4096 programas com semente distinta,
24 574 estados pós-instrução, todos os registos e flags coincidem com o
lowering modelado e com o verificador direto (zero divergências). 36
testes aprovados, 8 novos e 28 regressões da PR anterior. O backend C da
PR anterior em x86_64 continua a ser fallback portátil, não ARM nativo.

```sh
python -B -m unittest -q test_extend_trace test_extend_trace_reference test_extended_ccr test_overflow_identity test_arm64_extend_lowering
python -B bench_extend_trace.py
```

Casos sintéticos de avaliação **não admitidos** a treino: não existe
clearance privada completa nem validação independente dos pesos. O
adaptador não foi executado no Windows por lease indisponível. Sem
alterações de routing, modelo, gates ou versão. Rollback: manter pai,
não importar módulo. Próximo passo: comparação controlada de respostas
do modelo isolado vs decomposição estruturada em holdout independente
(não estes testes), só se houver lease/margem, e qualificação ARM64
nativa; preservar rejeição conservadora de memória/exceções.
