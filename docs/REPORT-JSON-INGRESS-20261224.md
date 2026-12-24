# MORPHEUS — integridade JSON à entrada do comparador

## Hipótese e âmbito

O comparador CLI lia relatórios com json.loads sem hooks. Nomes de campos
repetidos podiam substituir silenciosamente evidência anterior, incluindo
identidade, configuração, contagem, completude e latência. Constantes não JSON
também eram aceites. A validação posterior não podia recuperar valores
descartados pelo descodificador. O erro existe tanto na comparação estrita
como na histórica. A documentação CPython 3.12.16 confirma o comportamento:
https://github.com/python/cpython/blob/v3.12.16/Doc/library/json.rst

A correção experimental exige UTF-8 e rejeita nomes repetidos em qualquer
objeto (mesmo quando o valor é idêntico, ou o nome usa escapes equivalentes),
NaN, Infinity e -Infinity antes da comparação. Não altera o modelo,
o cálculo de métricas, os gates nem a semântica de retoma. A rejeição CLI
não imprime o conteúdo do documento.

## Evidência independente e reproduzível

Base imutável: c1348a66713c74ad5ca655e15d64d3116c683e78 (PR #34).
Os 32 ficheiros Python de origem foram conferidos por hash Git. Em ambiente
isolado CPython 3.12.16, os mesmos 40 casos negativos (10 mutações, lado
baseline/candidato, comparação estrita/histórica) eram todos aceites na
referência e foram todos rejeitados pelo candidato. Dois controlos positivos
preservaram o resultado esperado. Suite final: 122/122 grupos, incluindo os
120 preexistentes, sem falhas.

```sh
python -B -m unittest discover -q
python -B bench_report_json_ingress.py --baseline /path/to/baseline/compare_reports.py --pairs 40
```

Benchmark CLI real de entrada, descodificação, comparação e saída, com
fixtures sintéticas e arranque de processo incluído: 40 pares alternados,
80 resultados idênticos. Última medição (CPU affinity idêntica, uma CPU):
P50 123,555 → 123,316 ms; P95 168,222 → 181,045 ms. As medições anteriores
com implementação intermédia também mostravam P95 maior. Não há ganho
de latência demonstrado; a cauda observada piorou e precisa ser qualificada
nativamente antes de qualquer instalação. A referência continua intacta; este
patch deve ficar em draft/staging. Não é uma medição de inferência nem
do percurso Morpheus fim-a-fim.

A mudança não atesta a autenticidade dos relatórios, não detecta
documentos semanticamente falsos sem campos duplicados, e não impõe um
limite de tamanho ou intervalo para todos os valores numéricos. O teste
não usa nem altera dados, treino, checkpoints ou modelos reais.

Próximo passo: revalidar a PR #34 sob lease autorizado e qualificar esta
alteração em ambiente nativo com a mesma configuração, mantendo a
proteção de inferência interativa. Sem merge, promoção ou deploy.
