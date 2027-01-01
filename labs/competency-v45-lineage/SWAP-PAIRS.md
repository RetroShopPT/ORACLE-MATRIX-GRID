# SWAP em V45 com três perguntas por operando

A validação anterior agrupava operandos e os seus inversos antes da
renderização. Se o texto da segunda pergunta mudar depois desse passo,
as listas de operandos podem continuar iguais. O ensaio novo reconstrói
cada linha, incluindo a ordem e a resposta esperada, e verifica a lista
de entrada contra um resumo SHA-256 independente.

A pergunta direta pede o resultado sem sinal. Duas perguntas independentes
pedem a palavra baixa e a alta antes da rotação. Por exemplo, para 65538,
as palavras são 2 e 1. A ferramenta calcula 2 × 65536 + 1 = 131073.
Avaliar separadamente a resposta direta, os dois subpassos e o resultado
assistido. A primeira divergência segue a ordem baixa, alta. Um subpasso
inválido impede a recomposição. O âmbito exclui as flags.

## Como reproduzir

Usar `python -B -m unittest discover` e `python -B bench_swap_pairs.py`.
As duas passagens usam as mesmas entradas e a exclusão de pares inversos.
O ensaio injeta mudanças de operando, rótulo, ordem, fuga da resposta e
limite insuficiente, com um token sintético por algarismo.
O controlo por operandos deixou passar 1280 alterações. A validação
adicional detetou as 1280 e conservou os 256 controlos válidos.

Para um tokenizador real fornecer a `verify` o tamanho da pergunta com
o modelo de conversa aplicado e o tamanho da resposta decimal sem tokens
especiais. Reservar uma posição para terminar a resposta e verificar a
janela de contexto com todo o limite. Apenas o texto da pergunta e a
instrução de sistema podem entrar na inferência. Verificar os tokens de
fim reais antes de chamar `diagnose`. Uma resposta de referência que cabe
no limite não prova que o modelo termina. Não alterar a geração ativa.

O ensaio é opcional e isolado. Não contém o conjunto reservado nem modifica
a fila, o treino ou os critérios de promoção.
