# MORPHEUS — integridade JSON na retoma de uma avaliação

Hipótese isolada: a retoma de um prefixo SQLite não deve aceitar um registo de
resultado com campos JSON repetidos, mesmo que o último valor passe a validação
semântica. A implementação anterior de `begin()` interpretava o JSON com o
comportamento normal de Python (último valor vence). A rejeição do NDJSON à
entrada não garante por si só a integridade da leitura posterior.

Referência exata: PR #34, commit
`fcd2d8455864feeeafc2c2bde762b7e749177096`,
`probe_checkpoint.py` blob `1f03e69a6d9475acf13a94e7dc81c2f9f7e00197`.
Consulta: [Python 3.12 — json, repeated names/object_pairs_hook](https://docs.python.org/3.12/library/json.html#repeated-names-within-an-object).

## Ensaio

Python 3.12.16, Linux x86_64, SQLite temporário e transporte sintético
protocol4; 24 casos públicos de teste de infraestrutura (não o holdout real).
Em cada variante, interromper após a primeira resposta e inserir uma chave
repetida à frente do valor legítimo, depois retomar pelo mesmo
`ProbeCheckpoint.begin()` / `model_probe.run()`. Inclui chave equivalente
escapada, valor repetido idêntico, marcador sintético, constante não JSON
e um BLOB. Nunca lê uma base de produção.

| Medida | Referência | Candidata |
|---|---:|---:|
| Registos ambíguos rejeitados antes de novo pedido | 0/15 | 15/15 |
| Variantes indevidamente retomadas | 15 | 0 |
| Pedidos sintéticos totais (inclui o primeiro por variante) | 360 | 15 |
| Linhas SQLite finais somadas | 360 | 15 |
| Retomas válidas (TEXT canónico, com espaços e BLOB) | 3/3 | 3/3 |
| Casos corretos em cada retoma válida | 24/24 | 24/24 |

A candidata deixa as 15 linhas ambíguas inalteradas; a exceção não devolve o
marcador sintético. Regressão: 117 testes anteriores conservados, 120/120
na candidata; na referência os novos controlos de rejeição falham em 15
subcasos (teste legítimo passa). Não se executou qualquer inferência real.

Custo em 8 pares alternados de 100 amostras por variante, reabertura e
`begin()` sobre as mesmas 24 linhas legítimas, ficheiro intacto; mediana das
estatísticas por par:

| µs | Referência | Candidata |
|---|---:|---:|
| P50 | 358,723 | 393,103 |
| P95 | 1 333,878 | 1 720,505 |

P50 +34,380 µs (+9,6%); P95 variável, sem promessa de melhoria de latência.
O custo é aceite em staging por prevenir retoma indevida; não é comprovado
em Windows nem no percurso real. Não há validação criptográfica de conteúdo
nem prova de que uma base real foi afetada. Mantém-se a validação semântica,
o comportamento de TEXT/BLOB legítimo, a exclusão de temporização entre
sessões e a exigência de lease externo.

## Reproduzir

```sh
python -B -m unittest discover -q
python -B bench_checkpoint_json_shape.py --baseline /path/to/pinned/probe_checkpoint.py
```

O benchmark verifica o blob inicial. O próximo passo é a validação nativa
autorizada do commit completo em staging; nenhuma promoção, merge,
alteração de ficheiros ativos, cadência ou modelo.
