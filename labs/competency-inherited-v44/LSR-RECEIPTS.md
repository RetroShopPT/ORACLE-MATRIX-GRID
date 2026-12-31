# Verificação dos recibos de LSR.W

Na avaliação de LSR.W #1 por blocos, a cadeia dos resultados não cobre os tempos nem a memória do recibo. Guardar o SHA-256 de cada ficheiro completo por ordem num registo independente e validar também a cadeia dos resultados detetou 10 de 10 alterações sintéticas de telemetria que o controlo anterior aceitou. Uma sequência parcial continua sem pontuação global.

## Ensaio reproduzível

Nesta pasta, executar `python -B -m unittest test_lsr_receipts` e
`python -B -m unittest discover`. O controlo reproduz o âmbito da
verificação anterior sobre três recibos sintéticos. Confirma o primeiro
ficheiro, o plano, a dimensão do lote, os resultados e a última impressão
digital da cadeia. O ensaio altera isoladamente o pico de memória, a duração
total, o carregamento ou uma das duas durações de geração nos blocos 1 e 2.
Cada alteração soma uma unidade ao valor original. Os mesmos dez casos
passam pelas duas funções. A referência aceita 10 e o verificador aceita 0.
Ambos preservam os resultados válidos. O teste completo percorre 30 blocos
sintéticos de 20 casos, com dados alheios à avaliação do modelo.

## Utilização e limites

Passar a `lsr_receipts.verify` os bytes lidos uma vez por ficheiro, por ordem,
os hashes externos em `pins`, o último resumo de resultados em `anchor`,
o hash do plano em `plan_hash` e o lote em `batch`. O chamador verifica o
plano, as entradas e a origem dos hashes. Não reconstruir os valores de
confiança a partir dos ficheiros em análise. Uma alteração de formatação
também invalida o recibo. Conservar os originais e investigar em caso de
divergência. No primeiro registo de um bloco, recolher o hash na publicação
e conferi-lo na releitura antes de o guardar separadamente.

O validador destina-se ao formato atual de 20 casos por bloco, máximo de
64 KiB por recibo, tempos em segundos e intervalos UTC sequenciais.
A duração monotónica inclui a preparação anterior ao início em UTC.
Reserva-se uma tolerância de 2 ms para arredondamentos. Um ajuste do
relógio pode exigir revisão. O leitor rejeita chaves repetidas e tempos
não finitos. Referência para o comportamento por omissão do descodificador
[JSON do Python](https://docs.python.org/3/library/json.html#standard-compliance-and-interoperability).

A verificação não prova a exatidão dos sensores, a independência do treino
ou a qualidade do modelo. Não altera o avaliador, a fila ou a produção.
Para voltar à leitura anterior basta deixar de invocar o suplemento,
conservando os recibos e a respetiva auditoria.
