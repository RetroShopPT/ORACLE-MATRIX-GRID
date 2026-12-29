# NEO: excluir o par comutado em perguntas ADD.B carry-only

Hipótese: a projeção ordenada de dois bytes aceita como inédita uma
pergunta sobre carry de ADD.B cuja ordem dos operandos foi invertida.
Para esta saída isolada, C = (a + b >= 256), logo a troca conserva os
operandos relevantes e a resposta. Canonicalizamos apenas essa família
com min/max, sem reduzir por resposta (pares distintos que dão o mesmo
carry não são equivalentes). Não aplicar a SUB.B borrow, MOVE.B de
registo completo ou outras famílias. A equivalência dos bytes não
certifica equivalência semântica geral nem exclui pré-treino.

## Validação
- Referência: projeção ordenada existente. Candidata: mesma fonte,
  mesmos alvos, mesma métrica de sobreposição; apenas canonicalização
  específica de ADD.B carry. Unknown continua a não provar novidade.
- 65 536 pares de bytes verificados contra referência independente de
  propagação bit a bit; 32 896 classes não ordenadas.
- 6 novos testes + 33 regressões de linhagem/histórico, 39/39 aprovados
  em Python Linux isolado e Windows nativo.
- Auditoria read-only de banco sintético local: 24 000 apresentações
  de treino e 3 000 alvos de validação, 3 000 alvos de teste, mesma
  geração e os mesmos alvos nas duas projeções.

| Alvos | Hits ordenados | Hits candidatos | Falsos negativos adicionais detetados |
| --- | ---: | ---: | ---: |
| Validação (3 000) | 1 229 | 1 235 | 6 |
| Teste (3 000) | 1 224 | 1 238 | 14 |
| Holdout anterior: regressão (18), contra banco completo | 6 | 7 | 1 |
| Holdout anterior: inéditos (20), contra banco completo | 8 | 8 | 0 |

O banco prospetivo não é o treino efetivo do adaptador: não afirmar
contaminação efetiva a partir destes números. Em dois relatórios
imediatos com artefactos e fingerprints verificados, 0/10 validação
e 0/10 teste em ambas as projeções, mas a verificação de ancestralidade
total recusou a âncora de avaliação independente. Não reutilizar o
holdout automaticamente nem medir ganho do modelo com estes resultados.
Capacidade residual só do banco completo: 30 033 de 32 896 classes
ADD.B carry não observadas; isto é um limite superior, não clearance.

Tempo da comparação conjunta de cada alvo de 3 000 no Windows:
33,63 ms (validação) e 32,79 ms (teste); não é ganho de latência de
Morpheus. Sem aquisição de lease de treino, inferência, mudança de
currículo, gate, ficheiro de produção ou promoção. Próximo passo:
verificar a nova raiz de linhagem e exclusões de todas as gerações,
prática, bancos e avaliações; congelar uma quota por competência
antes de observar respostas, com referência independente. Comparar pai
e filho apenas com lease e aprovação exigida se alterar política ativa.
Nenhum prompt, resposta ou seed de avaliação foi publicado.
