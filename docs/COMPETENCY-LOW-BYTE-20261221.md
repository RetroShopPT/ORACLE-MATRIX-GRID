# Competência de byte baixo — comparação decimal/hexadecimal (21-12-2026)

Continuação do candidato estruturado rejeitado (PR #28, ebf68bb).
Hipótese única: alterar somente a representação do operando melhora a
extração do byte baixo de um inteiro sem sinal de 32 bits.
Não corresponde a comportamento de instruções ou exceções do 68000.

## Método

- 24 palavras novas, oito em cada intervalo 16/24/32 bits, com 24 bytes
  baixos distintos e valores-limite. Cada palavra é apresentada em decimal
  e hexadecimal de oito dígitos, com a mesma instrução de saída decimal.
  São 24 pares, não 48 exemplos independentes.
- Excluídos 88 033 literais uint32 de 60 160 textos das fontes auditadas
  (banco v42 de 60 000 linhas, prática M68K, holdouts anteriores e splits
  estruturados). Zero sobreposição de palavras na projeção verificada;
  não garante ausência de rótulos coincidentes, outras fontes ou pré-treino.
  Sem treino neste ciclo; o conjunto é apenas de avaliação.
- Referência C usa resto por 256, implementação Python usa máscara binária.
  2 048 palavras por nó, ambas as representações, 5/5 grupos em Windows
  e Linux (execução direta isolada, não despacho GRID). Os mesmos vetores
  não são somados entre máquinas.
- Qwen2.5-Coder-1.5B-Instruct, revisão
  83c0546c452cd88e9908dcfa0968418d5e3da467, NF4 4-bit; greedy, batch=4,
  máximo 8 novos tokens, ordem decimal/hex alternada por lote. Primeira
  tentativa adiada por lock; retoma adquiriu a lease existente em 9,031 s.
  Sem alterar gates, modelo, currículo ou coordenador.

## Resultados

| Métrica | Decimal | Hexadecimal |
|---|---:|---:|
| Modelo: respostas decimais válidas de 0 a 255 | 18/24 | 0/24 |
| Modelo: resultado correto | 1/24 | 0/24 |
| Modelo: geração total local | 8,438 s | 7,985 s |
| Modelo: mediana por batch | 1,328 s | 1,328 s |
| Ferramenta determinística: resultado correto | 24/24 | 24/24 |
| Ferramenta: mediana parse+cálculo | 1,8 µs | 1,8 µs |
| Ferramenta: P95 parse+cálculo | 2,0 µs | 1,9 µs |

Um acerto perdeu-se, zero ganhos, 23 pares errados nas duas condições.
O avaliador não conservou respostas brutas, por isso não é possível
dizer se a saída inválida hexadecimal era texto, número hex ou truncamento.
Não inferir causa ou melhoria apenas pelo formato.
A carga local do modelo foi 7,781 s e o pico CUDA alocado 1 691 278 336 bytes.
A medição de ferramenta é um microbenchmark de 1 200 chamadas por condição
(24 perguntas repetidas 50 vezes), não latência HTTP nem TTFT.
A vantagem temporal aparente da geração hexadecimal não compensa a
regressão de precisão; não promover a representação como solução.

## Decisão

Hipótese rejeitada. A ferramenta é exata no âmbito estrito testado, mas
isto não demonstra conhecimento nos pesos. Próxima hipótese: integração
experimental em shadow de uma rota determinística com gramática fechada,
rejeição de ambiguidades e métricas ponta-a-ponta, comparando o percurso
Morpheus existente com a mesma bateria autorizada. Preservar fallback,
respostas não numéricas, gates e separação treino/teste. Não integrar em
produção sem validação/rollback. Não repetir o mesmo benchmark como treino.

Código e testes públicos são genéricos e não incluem as palavras do
holdout, sementes, resultados privados, caminhos locais nem o wrapper
de admissão.
