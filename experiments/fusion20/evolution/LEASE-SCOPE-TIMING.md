# Medição experimental do âmbito de um lease

Hipótese: distinguir tentativa de entrada, corpo do contexto e saída,
sem alterar a exclusão mútua ou a política de admissão. Uma data de
conclusão de um relatório por si só não identifica nenhuma dessas fases.
O wrapper recebe um context manager existente e não cria outro lock;
não escreve logs/muda prioridades e não converte exceções. O resultado
é disponível após falha de entrada ou retorno/falha de saída.

O tempo do corpo é um limite inferior do tempo de posse *se* o contexto
mantiver o lock durante todo o corpo. O intervalo incluindo entrada e
saída é um limite superior apenas quando a libertação é garantida pelo
contexto subjacente. Uma falha de saída não fornece esse limite. Não
infere ownership, disponibilidade futura, nem um orçamento de execução.
Não deve ser interpretado como autorização para iniciar trabalho.

## Qualificação

Python 3.12.16; ficheiro sintético temporário exclusivo, filho independente
com lock nativo e handshake limitado, 4 cenários (ocupado, libertado,
exceção no corpo, nova aquisição); 200 pares alternados de tentativas
bem-sucedidas, medição de todo o percurso da tentativa, mesma máquina e
mesmo ficheiro por comparação. O conteúdo manteve o SHA-256. A referência
sem wrapper acertou 4/4 estados, mas separou 0/4 fases; a candidata acertou
4/4 estados e forneceu evidência de fase 4/4. Não usa locks reais da
aplicação. O teste não altera processos de produção.

| Ambiente | Referência P50/P95 (ns) | Candidata P50/P95 (ns) |
| --- | ---: | ---: |
| Windows AMD64 | 133800 / 167800 | 140450 / 171300 |
| Linux x86_64 isolado | 5039 / 7266 | 6301 / 12545 |

A primeira implementação usava monotonic_ns; em Windows 3.12.16
devolveu P50/P95 zero nos 200 pares (relógio GetTickCount64, resolução
observada de 15,625 ms). Rejeitada como medição de latência fina;
substituída por perf_counter_ns (QueryPerformanceCounter, resolução
indicada de 100 ns). Não se trata de melhoria de velocidade: o custo
incremental Windows medido foi 6,65 µs P50 e 3,50 µs P95. Diferença de
percentis não é percentil das diferenças. Sem estimativa de desempenho
real do serviço. Linux: 8 testes novos e 20 regressões anteriores;
Windows: 8/8 novos. Os testes cobrem propagação da exceção original,
falha de entrada/saída, supressão, relógio e utilização única.

Executar isoladamente:

```sh
python -B -m unittest -v test_lease_scope_timing
python -B qualify_lease_scope_timing.py
```

Não instalados nem ativados em produção. Próximo passo: antes de uma
eventual política de reserva de janela, qualificar a distribuição de
duração real nos pontos de entrada/saída, após aprovação se exigir
alteração substancial; conservar o lock existente e a prioridade
interativa. Retomar entretanto avaliação independente das competências
numéricas; sintéticos de infraestrutura não são aprendizagem de pesos.
