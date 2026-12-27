# Evidência sanitizada de recusa de lease (experimental)

Base: PR #61, commit `3cd073cf9d77a19c2fab782d922a875fe1026477`.
O preflight herdado distingue a aquisição do corpo/libertação, mas conserva
apenas `errno` numa aquisição recusada. Consequentemente, no Windows,
erros de acesso, partilha e bloqueio podem tornar-se indistinguíveis.
A documentação Microsoft distingue o erro de sistema do errno CRT:
[errno constants](https://learn.microsoft.com/en-us/cpp/c-runtime-library/errno-constants?view=msvc-170),
[_locking](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/locking?view=msvc-170),
[system error codes](https://learn.microsoft.com/en-us/windows/win32/debug/system-error-codes--0-499-).
O [msvcrt.locking](https://docs.python.org/3/library/msvcrt.html#msvcrt.locking)
pode levantar OSError sem expor o erro Windows específico.

A alteração acrescenta evidência numérica sanitizada (`errno`, `winerror`)
e uma categoria limitada ao código disponível. EACCES/EPERM sem código
Windows mantém-se ambíguo. Não inferir que existe um dono, que o lock está
obsoleto, que o processo parou, ou que se pode retomar. Sem alteração da
aquisição, ordem, libertação, gate, fábrica de locks ou tratamento de erros
no corpo. Nenhum retry, probing, remoção, ou acesso a ficheiros no
classificador. O erro mantém o mesmo formato nos casos normais; atributos
inválidos passam a null, evitando texto arbitrário no relatório.

## Medição e contraexemplos

Percurso idêntico de aquisição recusada com objetos OSError simulados,
12 casos com categorias conhecidas. A referência é a cópia exata do
preflight do commit pai (`preflight_baseline.py`, usado só no ensaio).
Seis relatórios distintos no baseline, 12 no candidato; os 13 pares de
categorias diferentes com representação antiga idêntica passam a zero.
12/12 categorias esperadas obtidas. A distinção só existe quando o código
adicional está disponível; não implica 12 diagnósticos de causas reais.
77/77 testes em Linux x86_64 (70 herdados e 7 novos), incluindo o controlo
nativo de contenção/libertação já herdado em ficheiro temporário isolado.
120 rondas alternadas, 12 recusas por ronda: P50 0,070326 → 0,076955 ms,
P95 0,393552 → 0,222715 ms. Sem alegar aceleração: custo mediano adicional,
variabilidade de medição; não é latência do Morpheus nem do scheduler.
Sem dados reais, sem ensaio nativo Windows neste benchmark, sem alteração
de produção. O diagnóstico da recusa real só é possível com evidência
disponível na própria exceção; código ausente continua ambíguo.

```sh
python -B -m unittest discover -q
python -B bench_lease_evidence.py
```

Próximo: validar num contexto isolado com a fábrica já autorizada, sem
alterar a política. Se persistir EACCES sem winerror, não presumir
contenção nem permissões; manter deferral e o histórico pendente. Rollback:
revisão pai; consumidores existentes podem continuar a usar label/errno.
