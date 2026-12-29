# Preflight antes da publicação do próximo recibo (experiência)

A implementação de referência de PR #75 rejeita corretamente um prefixo
corrompido, mas pode fazê-lo **depois de criar o próximo chunk**, deixando um
sufixo órfão evitável. A validação de nomes antes da publicação não prova os
bytes, os tipos de ficheiro nem a autoridade.

A implementação opcional `preflight_append_pin.py` conserva o replay integral
de referência e acrescenta readback estável e exato do prefixo existente,
verificação da âncora e revalidação da cadeia de autoridade **antes** de
publicar. O readback e a autoridade são novamente verificados após
publicação. Não há reparação, sobrescrita, aceitação de sufixos não fixados,
nem garantia de atomicidade entre ficheiros ou contra escritores hostis.

## Reprodução isolada

- `python -B -m unittest test_preflight_append_pin`
- `python -B bench_preflight_append_pin.py` (21 pares válidos, 20 pares por
  cada um dos 7 estados inválidos; alternância de ordem).
- Referência: commit 700d7c299cda632a47d0b1174279eab51db83f05,
  `verified_append_pin.py` SHA256
  d89ad4e8cd15b340a1219cf4828c5a58a18849a7b235eb76beb66bd965c4e664.

Todos os inputs são sintéticos de avaliação. A referência e a candidata
rejeitaram os 140 ensaios inválidos e nunca criaram pin nesses casos.
A referência deixou 100 sufixos órfãos evitáveis; a candidata zero.
140/140 inventários inválidos ficaram intactos, contra 40/140 na referência.
Os 21 pares válidos produziram pin, estado e tip iguais após nova recuperação.
Mutação após publicação e interrupção antes do pin continuam a deixar um
sufixo bloqueado para diagnóstico; não se altera a semântica de retoma.

Python 3.12.16 x86_64, fonte sintética de 25 601 linhas, percurso
recuperar → incremental → referência → publicar → pin → recuperar:
P50/P95 29,700/32,800 → 30,895/35,887 ms; 500 → 537 chamadas de guard.
Custo adicional de fiabilidade, não ganho de latência. Ver
`preflight-append-result.json`. 135 testes aprovados, incluindo 4 novos;
131 regressões anteriores também aprovadas com a candidata em substituição
isolada. A primeira descoberta de testes faltava copiar a referência C;
repetição completa após a cópia aprovada.

A candidata permanece separada. Não é uma autorização para a ativar, alterar
lease/guard, realizar treino ou declarar clearance. Validação Windows
original pendente e comparação nativa da nova candidata necessária.
