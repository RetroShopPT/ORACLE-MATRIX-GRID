# MOVE.W com previsões emparelhadas

A pontuação agregada não permite verificar se os dois métodos falham nos mesmos casos.
O teste `test_cancelled_gains` reproduz um empate com uma melhoria e uma regressão
em casos diferentes. O avaliador preserva ambas.

## Protocolo

- Congelar a ordem e os seis grupos de quatro casos antes da medição.
  Excluir sobreposição por metade efetiva na mesma função, incluindo a prática.
  Verificar a identidade do painel e do adaptador fora do avaliador.
- Usar `prompts(x, y)` e manter constantes modelo, instrução de sistema, geração,
  tamanho de lote e limites. Os pedidos de cada metade são independentes.
- Converter cada triplo com `predict`. Guardar localmente apenas operandos sintéticos,
  previsões numéricas limitadas e tempos. Uma saída inválida ocupa o seu lugar e falha.
- Chamar `score(cases, records)` com os casos originais na ordem congelada.
  Rejeitar séries truncadas, acrescidas ou reordenadas.
- Separar a previsão direta de 32 bits da composição assistida de duas previsões de
  16 bits. A composição usa a metade superior multiplicada por 65536 mais a inferior.
  Não corrige previsões usando as etiquetas. Registar o primeiro desvio na ordem
  formato, preservação, inserção. Contabilizar cada metade também em separado.
- Comparar o tempo de um lote direto com a soma dos dois lotes de subproblemas.
  A latência do lote inclui a tokenização, a geração e a descodificação.
  Não representa o tempo até ao primeiro token nem a latência do serviço de chat.

Os quatro casos de cada grupo partilham componentes. O conjunto serve para diagnóstico
e não estima generalização para todos os programas. Exclui CCR, memória e exceções.
Nenhuma escrita em produção, atualização de pesos ou admissão ao treino.

Reproduzir os controlos sintéticos nesta pasta com `python -B -m unittest discover`.

## Resultado de controlo

`test_equal_totals_can_hide_all_changes` constrói os valores de referência com
bytes em ordem big-endian. Em 24 casos, introduz um erro na metade inferior de
uma estratégia e na superior da outra, alternadamente. Os totais são 12/24 nos
dois caminhos. A comparação por entrada recupera os 12 ganhos e as 12 regressões.
São erros deliberados que validam o avaliador. Os dados e as previsões dos modelos
locais ficam excluídos do repositório.

## Diagnóstico do destino inalterado

Uma saída igual a D0 só demonstra erro quando as metades inferiores de D0 e D1
diferem. Para D0 inicial 0xABCD1234, usar D1 igual a 0xDEAD1234 mantém o valor.
Mudar D1 para 0xDEAD4321 exige 0xABCD4321. A função `unchanged_errors` distingue
os dois casos sem atribuir uma causa interna ao modelo. Este controlo foi
acrescentado depois da medição e pode ser aplicado às previsões guardadas.
