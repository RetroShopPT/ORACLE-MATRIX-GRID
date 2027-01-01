# Comparação SWAP por operando

Para cada operando, o avaliador compara a resposta direta com o resultado
obtido ao recompor as duas palavras de 16 bits. Cada variante recebe as
mesmas perguntas, sem rótulos. A ordem das variantes alterna entre grupos.
A via assistida inclui a recomposição determinística e exige duas respostas
válidas. A primeira divergência segue a ordem palavra baixa, palavra alta.

## Contrato de execução

Validar o conjunto congelado antes de chamar `run` em `swap_paired_run.py`.
O chamador controla os recursos e fornece uma função síncrona de geração
e uma função de verificação que interrompe o ensaio em caso de conflito.
Cada chamada recebe uma variante e as perguntas ordenadas de um único
modo. A função de geração é responsável por selecionar o adaptador certo,
manter a ordem dentro do lote e validar a terminação de cada saída com
`decode_evidence` antes de devolver os campos `complete` e `text`.
Consultar [o contrato de terminação](SWAP-TERMINAL.md).

Na fronteira da chamada, cada resposta recebe a variante e a pergunta.
A associação permite detetar trocas posteriores. Não deteta uma inversão
silenciosa dentro do próprio motor nem confirma por si só o adaptador
carregado. Erros de estrutura invalidam o ensaio inteiro. O resultado
guarda contagens agregadas, sem prompts nem texto de resposta.

O tempo assistido por lote soma a geração das duas partes do mesmo grupo
antes de calcular os percentis. Exclui a validação, a recomposição, a carga
e o percurso de rede. O primeiro passo de descodificação da palavra baixa
é a primeira medição dessa via. A latência vista pelo utilizador fica por medir.

## Reprodução

Executar `python -B -m unittest discover` nesta pasta do laboratório.
Em 128 controlos sintéticos de mistura, substituir a palavra alta incorreta
da candidata pela da referência deu 128 falsos acertos com a comparação
de texto sem identificação. A nova validação recusou as 128 misturas.
Em dois lotes com tempos alternados de 5 e 100 ms por componente,
somar os P95 isolados daria 200 ms. O P95 calculado por par foi 105 ms.
São testes de injeção de falhas. Não estimam incidência nem precisão real.

O módulo é experimental e opcional. Para o retirar basta não o importar.
Não altera serviços, treino, dados nem configuração de geração.
