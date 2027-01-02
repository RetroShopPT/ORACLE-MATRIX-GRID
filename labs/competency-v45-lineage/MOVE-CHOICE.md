# MOVE.W e ordem das opções

Em MOVE.W D1,D0, comparar a instrução selecionada nas duas ordens das opções. Uma posição fixa acerta 6/24 em cada ordem equilibrada e 0/24 nas duas em simultâneo. Um resultado numérico coincidente também não prova a seleção correta. Com D0=0x1234AB00 e D1=0x5678ABCD, inserir 8 ou 16 bits produz 0x1234ABCD. Com D1=0x567812CD, só a inserção de 16 bits produz 0x123412CD.

## Protocolo experimental

- Usar o painel de seis quartetos de `move_word.panel` congelado por hash.
  Rever a linhagem, as parcelas dos operandos e a prática antes da medição.
  Excluir menus já observados. A instrução correta pode já ser conhecida.
- Avaliar nos mesmos operandos a previsão decimal direta de `paired_move.prompts`
  e os dois pedidos de `move_choice.requests`. Manter o mesmo adaptador, a mesma
  instrução de sistema, geração determinista, máximo de 16 tokens e lotes de quatro.
  Usar cada permutação da ordem das três consultas uma vez nos seis lotes.
- A primeira série usa as 24 permutações das quatro instruções. A segunda inverte
  cada ordem. Cada lote tem uma resposta correta em cada posição. Aceitar apenas
  um algarismo de 1 a 4 com espaços opcionais. Não tentar reparar erros de formato.
- Guardar os registos como `(D0, D1, direto, escolha1, escolha2)`. Uma previsão
  inválida fica como `None`. Comparar os índices após desfazer as permutações.
  Medir acertos por ordem, consistência, acertos em ambas e regressões por entrada.
- Comparar separadamente o valor produzido por `execute` com uma referência por
  bytes. A função só aceita quatro índices fixos. Não executa texto do modelo.
  Os tempos por lote incluem tokenização, geração e descodificação. A decisão
  em duas ordens exige somar as duas latências. Não mede o chat.
- O ensaio mede uma família e uma única operação alvo. A seleção consistente
  pode resultar da memorização da operação. Não estima generalização nem atualização
  de pesos. Exclui CCR, memória e exceções. Manter o painel fora do treino.

## Reprodução

Na pasta deste laboratório, executar `python -B -m unittest discover`. Os testes
comparam 65 536 pares sintéticos em quatro operações com referências por bytes.
Incluem escolhas fixas, operações constantes, coincidências numéricas, respostas
inválidas, séries truncadas e reordenadas. Os resultados individuais do modelo
ficam fora do repositório.

Referências [Motorola MOVE](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=220),
[A64 BFI](https://www.scs.stanford.edu/~zyedidia/arm64/bfi_bfm.html) e
[A64 BFXIL](https://www.scs.stanford.edu/~zyedidia/arm64/bfxil_bfm.html).

