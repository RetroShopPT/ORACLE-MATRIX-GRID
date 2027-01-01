# Controlo de cópia decimal

Este ensaio separa uma falha de terminação de uma tarefa de cálculo.
O modelo recebe uma instrução de cópia e o número a repetir, sem operação
aritmética. Uma cópia exata não demonstra capacidade de executar SWAP.

Fixar o modelo, o tokenizador, a precisão, a ordem dentro de cada lote,
o limite, o sistema e a descodificação determinística. Usar controlos
inéditos e filtrar todos os operandos conhecidos antes da geração.
Incluir valores de comprimentos diferentes. Validar o comprimento da
resposta com um token de fim. A função `controls` recebe os valores
e um conjunto de inteiros a excluir. O chamador verifica a proveniência.

`compare` recebe os controlos, uma função de geração e uma função de
verificação dos recursos. A geração recebe variante, modo e perguntas
ordenadas. No modo original usar apenas o EOS de geração. No modo dual
usar também o EOS distinto registado pelo tokenizador. Obter uma lista
nova com `stop_ids` e passá-la só à chamada de geração e ao verificador
da mesma chamada. Manter o PAD original e usar a máscara de atenção.
Nunca truncar saídas anteriores para simular este ensaio.

Instrumentar os sufixos intactos com `swap_stop_audit.observe` e o contrato
de [terminação](SWAP-TERMINAL.md). Devolver as evidências ordenadas e os
campos `total_ms` e `first_step_ms` por lote. Uma resposta completa só conta
se o texto for exatamente o esperado, incluindo a ausência de espaços extra.
Alternar a ordem das variantes e dos modos entre lotes. Descartar a execução
incompleta. Guardar apenas totais e tempos agregados. O tempo do primeiro
passo não representa latência interativa.

Executar `python -B -m unittest discover` no laboratório. Os testes simulam
controlos repetidos, exclusões, interrupções, alterações ao texto, EOS
inválido e regressões. Não há escrita de configuração. Para retirar o
ensaio deixar de chamar o módulo.

## Ensaio sintético integrado

Usar o PYTHONPATH indicado em [SWAP-TERMINAL.md](SWAP-TERMINAL.md) e
executar `python -B bench_copy_boundary.py`. Cada uma das duas variantes
simuladas recebeu os mesmos 128 operandos em cada modo. Dos oito padrões
de geração injetados, dois passaram de resposta incompleta a cópia exata.
O total de acertos passou de 32 para 64 em cada variante. Também passaram
a existir 32 respostas completas erradas em vez de 16. Nenhuma foi
aceite como correta. Os tempos são fictícios e não são usados para avaliar
desempenho. Estes controlos foram desenhados para expor diferenças de
terminação e não estimam ganhos de precisão do modelo.


## Geração local isolada

Qwen2.5-Coder-1.5B-Instruct, NF4 com dupla quantização e cálculo FP16.
Comparação com e sem o adaptador experimental, em modo de avaliação.
Quatro lotes de quatro inteiros, descodificação gulosa, limite de 16
tokens. EOS original 151643, também usado para preenchimento. O modo
dual admite ainda 151645. Todas as gerações usaram a mesma máscara
para os mesmos dados de entrada.

Excluíram-se coincidências decimais exatas com os quatro lotes conhecidos
da linhagem, a prática verificada e os conjuntos anteriores consultados.
A exclusão não abrange o pré-treino. A revisão, os metadados e o tamanho
dos pesos base foram verificados, sem recalcular o hash integral desses pesos.

Revisão do modelo `83c0546c452cd88e9908dcfa0968418d5e3da467`.
O mesmo conjunto de 16 controlos foi usado nas quatro condições.

| Variante | EOS | Exatas | Erradas completas | Incompletas | P50 do lote (ms) | P95 do lote (ms) |
|---|---|---:|---:|---:|---:|---:|
| Base | original | 0 | 0 | 16 | 2584.609 | 2636.12 |
| Base | dual | 16 | 0 | 0 | 2216.087 | 2231.911 |
| Com adaptador | original | 0 | 0 | 16 | 2820.638 | 2868.31 |
| Com adaptador | dual | 16 | 0 | 0 | 2426.802 | 2502.077 |

Com o EOS original, os 16 sufixos de cada variante continham o token
151645 antes de 151643 e falharam a verificação de conteúdo. No modo dual
todas as sequências terminaram em 151645 e o texto passou na comparação
exata. Nenhuma perda emparelhada. Nenhum peso foi alterado.

O P95 por lote baixou 15,3% na base e 12,8% com adaptador. Com quatro
lotes por condição o P95 é o máximo observado. São tempos de geração
após aquecimento, sem o percurso do cliente. O primeiro passo P50 da
base subiu de 225,782 para 231,547 ms. O adaptador continuou mais lento
no total. Verificar a transferência para SWAP numa avaliação emparelhada
antes de propor alterações. Manter a configuração de produção.
