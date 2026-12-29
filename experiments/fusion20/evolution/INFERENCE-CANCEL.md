# NEBU · Cancelamento durante a reserva de inferência

## Diagnóstico

Na revisão `6a8a3d30326aa8d424a7a568224a675245a45e16` o observador
síncrono perdia o cancelamento de asyncio porque a exceção deriva de
BaseException. O cancelamento de concurrent.futures chegava a ser
registado, mas surgia como erro genérico.

A nova categoria `cancelled` cobre ambas as classes e conserva os quatro
campos do evento. O observador comunica a última fronteira visível
depois de a chamada terminar com erro e volta a lançar a mesma exceção.
Não repete pedidos, não altera os limites de tempo nem gere reservas.
KeyboardInterrupt, SystemExit e GeneratorExit ficam fora da recolha.
Se o destino também cancelar durante um cancelamento, prevalece o
cancelamento original. Se o destino lançar um cancelamento de asyncio
durante uma falha comum, esse novo cancelamento continua a propagar-se.

## Verificação

Python 3.12.16 em ambiente isolado. O mesmo teste injeta cada tipo de
cancelamento em dez pontos de um mecanismo sintético, desde a admissão
até ao retorno após libertação. Compara a sequência de chamadas e o
estado final do marcador com o percurso sem observador. Verifica a
identidade da exceção, a fase, a categoria e o número de verificações
de repouso. Há também testes com dois objetos Future realmente cancelados.

| Critério | Referência | Candidata |
| --- | ---: | ---: |
| Cancelamentos com evento | 10/20 | 20/20 |
| Fase, categoria e contagem corretas | 0/20 | 20/20 |
| Comportamento e marcador preservados | 20/20 | 20/20 |
| Falhas anteriores classificadas | 12/12 | 12/12 |

Os 14 testes focados passaram e voltaram a passar em 20 repetições.
A descoberta completa na pasta passou de 86/87 antes dos novos testes
para 93/94 na candidata. Em ambos os casos test_evolution.Test.test_pairs
ficou sem a dependência translate45. Nenhuma simulação substituiu esse módulo.

## Reprodução

Na pasta desta experiência, guardar a versão de referência numa pasta
temporária vazia. O comparador importa código Python local, pelo que
só deve receber a revisão verificada. Para obter a pontuação da base,
executar o mesmo test_inference_cancel.py numa cópia da pasta que use
o inference_phase.py anterior.

```sh
git show 6a8a3d30326aa8d424a7a568224a675245a45e16:experiments/fusion20/evolution/inference_phase.py > ../phase_base.py
python -B test_inference_cancel.py
python -B -m unittest test_inference_cancel test_inference_phase
python -B bench_inference_cancel.py ../phase_base.py
```

Tempos em nanossegundos por chamada, incluindo a preparação sintética.
P50 e P95 das médias de 50 lotes de 200 chamadas, depois de dois lotes
de aquecimento, com ordem alternada e recolha de lixo entre lotes.

| Percurso | P50 base | P50 candidata | P95 base | P95 candidata |
| --- | ---: | ---: | ---: | ---: |
| Sucesso | 2854 | 2716 | 6356 | 4480 |
| Cancelamento asyncio | 2023 | 2630 | 2745 | 4802 |
| Cancelamento concurrent.futures | 2641 | 2523 | 5865 | 6222 |

O P95 aumentou nos dois percursos de cancelamento. No ensaio exploratório
também aumentou no sucesso. A variação impede concluir que há aceleração.
Estes tempos excluem rede, inferência e arranque do processo.

## Limites e decisão

Manter em laboratório. Um cancelamento antes e outro depois de libertar a
reserva podem ambos surgir como `after_idle`. O mesmo vale para a admissão
e para o intervalo entre criar o marcador e chamar a execução. A fase
não permite decidir se é seguro libertar recursos. O observador só vê
exceções propagadas pela chamada síncrona. Não deteta uma tarefa assíncrona
cancelada depois do retorno, a morte do processo ou um erro absorvido
internamente. Não permite reconstruir a causa de incidentes anteriores.
Para recuar, conservar o observador da revisão de referência.

- [Exceções de asyncio](https://docs.python.org/3.12/library/asyncio-exceptions.html)
- [Cancelamento de Future](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.CancelledError)
