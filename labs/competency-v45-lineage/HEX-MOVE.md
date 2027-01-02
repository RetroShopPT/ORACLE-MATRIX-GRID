# MOVE.W e representação dos operandos

Em MOVE.W D1,D0, com D0 fixo, inverter apenas o bit 15 de D1 deve inverter apenas o bit 15 do resultado em D0. O XOR correto entre as duas previsões não basta para provar a inserção. Se ambas tiverem o bit 0 errado, o XOR continua a ser 0x8000. É preciso validar cada valor completo contra uma referência independente.

## Comparação

1. Congelar os seis quartetos de `move_word.panel` e verificar o respetivo SHA-256.
   Excluir por função as metades já observadas no conjunto de treino, validação,
   teste e prática conhecido. Revalidar os controlos contra as mesmas fontes.
2. Usar `with_controls` para acrescentar um lote de quatro destinos que devem
   permanecer iguais. Mantê-lo fora da taxa de acerto dos 24 casos principais.
3. Aplicar `paired_inputs` sem indicar o resultado. Só os operandos mudam de decimal
   para hexadecimal, com prefixo 0x e oito algarismos. Pedir em ambos os casos um
   inteiro decimal sem sinal de 32 bits. Manter adaptador, geração determinista,
   limite de 16 tokens e lotes de quatro. Alternar a ordem por lote.
4. Preservar cada falha de formato com `predict_pair`. Usar `compare` com os
   quartetos originais. Medir a latência do lote entre tokenização e descodificação.
   Não incluir os quatro controlos no tempo dos seis lotes principais.
5. Registar acertos, ganhos e regressões por entrada, cópias indevidas, primeiro erro
   de preservação ou inserção e sensibilidade nos 12 pares. Repetir a verificação
   com os primeiros dois bytes de D0 e os últimos dois de D1 em ordem big-endian.

## Controlos executáveis

Executar `python -B -m unittest discover` nesta pasta. A cópia cega de D0 passa
nos quatro controlos e falha nos 24 casos principais. A referência por bytes
passa nos 28. No ensaio de erros deliberados, as 12 diferenças por XOR estão
certas e nenhum dos 12 pares tem os dois resultados certos. O avaliador recusa
também grupos invertidos que conservem a mesma relação de XOR.

A experiência avalia o valor de D0, sem CCR, memória ou exceções. Os grupos estão
correlacionados e a exposição no pré-treino é desconhecida. O painel fica fora de
treino e não fundamenta uma promoção. Ver [MOVE-WORD.md](MOVE-WORD.md) para
as referências M68000 e A64. As previsões locais ficam fora do repositório.

