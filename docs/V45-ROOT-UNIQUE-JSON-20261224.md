# NEO — relatórios V45 com nomes JSON únicos

Hipótese: um pin SHA-256 correto autentica os bytes contra o pin
fornecido, mas não garante uma interpretação única. O preflight de
linhagem V45 aceitava objectos com nomes repetidos: a última ocorrência
suprimia a anterior, mesmo quando contraditória sobre a raiz, o pai ou
o estado de promoção.

Referência PR #28: `5a54c6e6ab3091429b7dd5ee2e0b79342f3047b8`,
blob `56a736721c89d875c78462adfd762425c0083931`. Os seis ficheiros
Python de referência foram conferidos pelas impressões digitais Git.
A alteração no laboratório verifica todos os membros de cada objecto
com `object_pairs_hook` antes de validar o schema. Nomes iguais em
objectos distintos permanecem válidos; nomes escapados que decodificam
para o mesmo texto são duplicados. Rejeita também repetições idênticas
para não depender de políticas de resolução de conflitos. O motivo
estável é `duplicate_json_member`. O pin continua obrigatório.
RFC 8259 §4 descreve a falta de interoperabilidade de nomes repetidos:
https://datatracker.ietf.org/doc/html/rfc8259#section-4 ;
documentação do descodificador Python:
https://docs.python.org/3/library/json.html#repeated-names-within-an-object .

## Evidência independente

CPython 3.12.16, Linux x86_64, ambiente isolado de verificação, sem
acesso a modelos ou dados de avaliação. A suite pré-existente passou
5/5 grupos. A nova regressão produziu 12 falhas na referência:
cada relatório tinha um pin correto, inclusive a ligação ao pai
quando a raiz era modificada. Casos: promoção, adapter_saved,
prior_experimental, modo, pai, digest, split, nomes escapados e
duplicados idênticos. Quatro controlos válidos preservaram a resposta
completa; candidato final 6/6 grupos incluindo 16 novos casos,
4/16 → 16/16 decisões corretas, 12 → 0 falsos aceites, sem mutação
dos ficheiros.

Três ensaios, ordem AB/BA por par, 800 pares por ensaio. P50/P95 em µs:

| Ensaio | Válidos P50 ref. → cand. | Válidos P95 | Inválidos P50 | Inválidos P95 |
|---|---:|---:|---:|---:|
| 1 | 542,896 → 574,851 | 2050,636 → 1875,152 | 567,317 → 353,682 | 2090,312 → 1580,640 |
| 2 | 569,427 → 589,317 | 2770,896 → 2962,608 | 648,587 → 374,728 | 3276,498 → 2289,106 |
| 3 | 561,987 → 583,247 | 1889,132 → 2125,101 | 614,299 → 364,193 | 2558,273 → 1712,967 |

Total 2 400 pares, decisões estáveis. O custo de validação nos válidos
aumentou a mediana em aproximadamente 3,5–5,9%; P95 variou. Os inválidos
terminam mais cedo. Aceitar este custo em staging em troca de correção
da proveniência; não há ganho de latência de inferência nem de pesos
demonstrado. Não é uma alteração aos gates de produção ou à política
de treino. Não prova existência de duplicados nos relatórios reais,
independência de dados nem resolução da falha de aprendizagem V45.
A validação nativa permanece pendente de uma janela autorizada.

## Reprodução

Na pasta `labs/competency-v45-root`:

```sh
python -B -m unittest -q
python -B benchmark_duplicate_keys.py --baseline /path/to/previous/root_preflight.py --repeats 50
```

As fixtures são sintéticas, reservadas a regressão, não a treino.
