# SWAP com prova de fim de resposta

A avaliação direta usa um número de 32 bits. A assistida recompõe duas
palavras de 16 bits. Cada resposta tem de terminar com o EOS configurado
na geração. Um descodificador que omite tokens especiais pode devolver
o texto esperado mesmo quando falta essa prova. O comparador permissivo
é um controlo sintético, sem pressupor uma falha no serviço.

O chamador valida o conjunto com `swap_pairs.verify`, conserva a associação
de cada pergunta à sua saída e fornece os sufixos tal como saíram da
geração, sem o prefixo de entrada. Nunca acrescentar padding manualmente.
Se PAD e EOS coincidirem, uma sequência preenchida posteriormente pode
ser indistinguível de uma resposta terminada. Excluir dados sem origem
confirmada. Não misturar candidatos nem passar rótulos ao modelo.

Usar `decode_evidence` com os IDs efetivos de geração, a lista completa
de tokens especiais e descodificação sem os ocultar. Uma saída incompleta
invalida apenas a via afetada. Uma falha estrutural invalida o lote.
O resultado conserva só indicadores de diagnóstico.

## Reprodução

Na pasta deste laboratório, executar `python -B -m unittest discover`.
Para o ensaio integrado, incluir no PYTHONPATH a pasta
`labs/competency-v45-transfer` da revisão
`fa3e3d703c3369a2cdc7ea443f95bd551ad548e8` e executar
`python -B bench_swap_terminal.py`. Usa três módulos dessa revisão,
`token_contract.py`, `paired_run.py` e `frozen_transfer.py`.

Em 128 operandos sintéticos, cada uma das três saídas foi alterada
isoladamente. Houve dois formatos válidos e cinco violações por saída.
O primeiro desvio reproduzível foi um número correto sem EOS.

| Critério | Texto com tokens especiais ocultos | Sufixo verificado |
|---|---:|---:|
| Aceitações válidas | 768/768 | 768/768 |
| Aceitações indevidas | 1920/1920 | 0/1920 |

O ensaio com o tokenizador local de Qwen2.5-Coder-1.5B-Instruct produziu
as mesmas contagens do ensaio com dígitos sintéticos. Nenhum exemplo
veio de geração do modelo. As proporções resultam de injeção deliberada
de falhas e não estimam a sua frequência no uso normal. Não há alteração
do treino ou da configuração de geração. Para retirar a experiência basta
deixar de chamar o módulo da avaliação.
