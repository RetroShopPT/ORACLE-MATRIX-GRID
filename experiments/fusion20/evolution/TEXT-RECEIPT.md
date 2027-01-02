# Morpheus · Confirmação de respostas de texto

30 de dezembro de 2026 · Laboratório · Referência `ccbc335458321c11830102f61bf18cd7c801582b`

Uma chamada síncrona pode devolver JSON parcial. Também pode devolver
texto final e falhar ao verificar o repouso do motor. Mesmo com repouso
confirmado, o diagnóstico de fase anterior classifica duas falhas distintas
como `after_idle`, uma antes de libertar a reserva e outra durante a saída
do mecanismo de proteção, depois da libertação.

## Contrato experimental

O [formato de chat do Ollama](https://docs.ollama.com/api/chat) distingue
o fim da geração (`done`) do motivo (`done_reason`). Este perfil local
é conservador. Abrange apenas texto síncrono sem transmissão incremental.
Exige um objeto JSON sem campo de erro, booleano verdadeiro, motivo
`stop`, mensagem do assistente com texto visível segundo o teste de
espaços em branco e sem chamadas a ferramentas. Um motivo ausente
fica por confirmar. Uma resposta que pede uma ferramenta pode ser válida
noutro percurso. A verificação não mede correção factual nem garante
que o texto satisfaça o pedido.

Uma instância de `TextReceipt` acompanha uma única chamada no processo
responsável pela reserva. O simulador regista quatro momentos.

1. `answered` classifica a resposta devolvida pela execução.
2. `checked` observa cada resultado da verificação de repouso posterior.
3. `released` regista a conclusão da libertação existente, só depois do
   seu sucesso. O observador não executa a operação.
4. `finish` recebe uma vez a indicação de retorno normal do mecanismo
   de proteção. Uma exceção corresponde a falso.

O relatório guarda categorias e indicadores. Não inclui o pedido, a
resposta, mensagens de erro, identificadores ou dados do sistema.
A ausência de confirmação de libertação deixa o estado por apurar.
O registo não prova que o motor continua livre, que o cliente recebeu
a resposta ou que é seguro iniciar outro trabalho. Uma falha abrupta
pode impedir qualquer registo. Não existe persistência nem integração
com um serviço ativo.

## Comparação reproduzível

Na pasta deste laboratório, com Python 3.12, executar

```sh
python3 -B -m unittest test_text_receipt test_inference_phase test_inference_cancel
python3 -B bench_text_receipt.py
```

A referência simula a decisão de marcar como concluída uma resposta
depois do retorno normal da proteção e da extração do texto com valor
vazio por omissão. A candidata acrescenta uma classificação independente.
O estado original e a sequência de operações mantêm-se nos dois braços.

- Entre 16 objetos sintéticos, ambas as versões reconheceram os dois
  exemplos válidos. A referência confirmou ainda 14 casos sem evidência
  suficiente para este perfil. A candidata confirmou zero desses 14.
  Esta amostra adversarial não estima a taxa de erro em utilização real.
- As 96 combinações dos 16 objetos com seis percursos mantiveram
  as mesmas operações, o mesmo estado simulado da reserva e o mesmo
  resultado original. Foram ainda verificadas 1 365 sequências de zero
  a cinco eventos, incluindo repetições e eventos fora de ordem.
- Em Linux isolado, Python 3.12.16, passaram 70 testes de referência
  e 78 na candidata, incluindo 20 injeções de cancelamento anteriores.
- Para o caso normal, 100 lotes alternados de 500 chamadas por versão
  após dez lotes de aquecimento. P50, P95 e P99 das médias por lote
  passaram de 365, 615 e 777 ns para 1 473, 2 294 e 2 674 ns.
  Existe custo adicional. A medição exclui rede, modelo, disco e chat.

## Decisão

Manter em laboratório. Antes de integrar, verificar a compatibilidade
com os formatos realmente emitidos, a entrega ao cliente e a ocorrência
de falhas entre a operação e o registo. Preservar a recusa em caso
de dúvida. Para recuar, descartar os quatro ficheiros experimentais.
Nenhum mecanismo de recuperação ou alteração de política foi ativado.
