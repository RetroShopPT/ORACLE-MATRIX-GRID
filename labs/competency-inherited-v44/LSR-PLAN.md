# Validação do plano na retoma de LSR.W

O verificador de recibos pressupõe que o chamador já autenticou e conferiu o plano. Este suplemento de leitura liga os campos do plano à cadeia verificada sem carregar modelos. O executor original já comparava o método no arranque. O teste mede a cobertura do verificador isolado.

A função `checked_extension` recebe os bytes do plano, um SHA-256 externo, a especificação e os mesmos recibos e âncoras de `extension`. Reconstitui a especificação, os 600 pares de pergunta e resposta e a assinatura do método. Para esta experiência, há 30 blocos de 20 e lotes de quatro. A resposta pedida é o bit menos significativo original. Não aceita chaves JSON repetidas. O chamador continua responsável por validar as origens, exclusões, pesos, configuração e autorizações.

## Ensaio reproduzível

Executar `python -B bench_lsr_plan.py` e `python -B -m unittest -q test_lsr_plan` nesta pasta. A referência confere o hash externo do ficheiro e chama `extension`. Os dois percursos recebem os mesmos bytes e valores de controlo por cenário. Em cada caso inválido, o plano já tem um hash correspondente aos seus próprios bytes. O problema é a incoerência interna ou com a execução declarada.

| Cenários sintéticos | Referência | Suplemento |
| --- | ---: | ---: |
| Plano coerente aceite | 1/1 | 1/1 |
| Incoerências rejeitadas | 0/7 | 7/7 |

Os casos negativos alteram o lote, os pesos declarados, o resumo do método, a ordem das perguntas, o modo, o número de blocos ou a unicidade de uma chave. A cadeia válida conserva o mesmo resultado. Os metadados sintéticos nunca contribuem para a pontuação. Antes do último bloco, a pontuação mantém-se ausente.

Sem alteração do executor ou dos critérios de admissão. Esta medição avalia a verificação de dados. A precisão dos modelos continua por medir no conjunto completo.
