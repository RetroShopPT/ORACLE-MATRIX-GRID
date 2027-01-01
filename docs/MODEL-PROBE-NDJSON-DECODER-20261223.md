# MORPHEUS — reduzir o custo da validação NDJSON (23/12/2026)

Continuação da hipótese de integridade da PR #34. A versão base deste ensaio é `6abc523112eeae3448e78cdf4ab1e659df1db4a1`, blob `85d24e63dbe22901ceb0fed95c940f860510eb21` (validador estrito, **não** a produção). O candidato é o blob `ca42c61c8e62409e0942e0b558d03982f0987579`.

## Hipótese

A validação anterior cria um descodificador JSON configurado por frame. Reutilizá-lo **por stream**, apenas para frames bytes com prefixo de objeto UTF-8 sem BOM, elimina inicializações repetidas. O teste de prefixo exclui UTF-16/32 com byte NUL ou BOM; a via antiga mantém-se para formatos menos comuns. A descodificação usa o mesmo tratamento de surrogates da biblioteca padrão. Não há estado partilhado entre streams, alteração da classificação, relaxamento de validação, alteração de protocolo/lease, cache de respostas ou ajuste do modelo.

A solução preserva a rejeição de chaves duplicadas, constantes não JSON, tipos de conteúdo inválidos e métricas contraditórias. Os fluxos SSE não foram alterados.

## Evidência independente

Linux x86_64, Python 3.12.16; ambiente isolado, sem requests a um motor real. Todos os dados são sintéticos públicos.

- 117/117 testes em cada árvore (113 prévios + 4 grupos novos: codificação, erro após frame válido, concorrência de streams e redação de erros).
- 25/25 variantes negativas da PR #34 preservam interrupção e prefixo durável.
- Comparação diferencial do percurso `parse_stream`: 6 000 sequências, 4 506 aceites e 1 494 rejeitadas em ambas, 0 divergências. Inclui Unicode, encodings de compatibilidade, bytes/bytearray, duplicados, corrupção e truncagem.
- 256 streams independentes, 4 threads no teste: sem contaminação entre streams; não corresponde a benchmark de inferência paralela.

### Microbenchmark de latência

Doze pares alternados de 300 amostras **por variante** em cada percurso. Mesmos frames e verificação do resultado em todas as amostras. Medianas dos P50/P95 de cada par, em µs:

| Percurso | P50 base | P50 candidato | P95 base | P95 candidato |
|---|---:|---:|---:|---:|
| 2 frames | 8,598 | 6,340 | 9,884 | 7,187 |
| 98 frames | 372,566 | 192,654 | 1263,324 | 702,893 |

P50: redução de 26,3% e 48,3%, respetivamente (12/12 pares melhoraram em ambos os percursos). Ganho absoluto de ~0,18 ms no fluxo longo. P95 sujeito à carga do ambiente; **não** é redução da latência de resposta do MORPHEUS, TTFT ou ganho de modelo. Nenhuma comparação com pesos ou deployment.

### Reproduzir

Em uma cópia isolada do candidato, executar:

```sh
python -B -m unittest discover
python -B bench_decoder_reuse.py --baseline /path/to/PR34-original/model_probe.py
```

O benchmark verifica o blob base e imprime o blob candidato, divergências e tempos. Não exige modelos, dados privados ou serviços externos.

## Conhecimento verificável

- Uma inicialização por frame custa mais que uma inicialização por stream; a reutilização só é segura se a validação e os limites de estado permanecerem equivalentes.
- Contraexemplos: `{"a":1,"a":2}`, `{"extra":NaN}`, encoding UTF-16LE de um objeto, bytes UTF-8 inválidos, e stream A que falha enquanto B termina. Não inferir que `content:false` equivale a texto vazio.
- Exercício: implementar e comparar dois parsers sobre fluxos válidos e inválidos, verificar diferenças de classificação/exceção, medir P50/P95 pelo mesmo caminho e distinguir custo do parser de tempo de inferência.
- A validação Windows do commit original permanece pendente de lease; não foi instalado código ativo. Próximo passo: revalidar a cadeia final sob o lease existente e só depois avaliar o candidato DeepSeek no conjunto congelado. Rollback: não aplicar a branch experimental.
