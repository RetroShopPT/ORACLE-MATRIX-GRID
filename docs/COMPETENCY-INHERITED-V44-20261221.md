# OLIE v44 — avaliação independente de adaptador herdado (21-12-2026)

Hipótese única: o candidato M68K `continuous-000684` (40 atualizações,
80 apresentações de treino, validação/teste internos 3→4/10) melhora
a competência relativamente ao **seu adaptador pai**, não ao modelo base.

O coordenador já verificou as partições internas (slot 5992934,
`verify_adapter_lineage_before_independent_evaluation`). Este ensaio
resolve a etapa distinta de linhagem e transferência; não repete o
treino nem a auditoria de partições.

## Método verificado

- Pai `continuous-000184`, filho `continuous-000684`; modelo
  Qwen2.5-Coder-1.5B-Instruct, revisão
  `83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 4-bit.
- Verificação de SHA-256 de relatórios, artefactos do pai e filho e
  resultado independente anterior do pai; uma única geração herdada,
  duas shards distintas, sem prática replay. Rejeição explícita de
  linhagem transitiva desconhecida ou adulterada.
- Regeneração das partições verificadas por hash: 200 linhas (200 chaves
  projetadas distintas), da linhagem efetiva de dois adaptadores.
  60 linhas de prática reconhecidas, 300 casos dos conjuntos de avaliação
  anteriormente gerados excluídos da seleção nova.
- 20 casos novos (dois por cada uma de dez famílias), independentes por
  chave projetada das partições efetivas, prática e avaliações conhecidas;
  20 casos anteriores de regressão do pai, hash confirmado e
  nenhuma colisão com as partições da linhagem. São 20 casos novos e
  20 repetidos, não 40 novos. Referência C: 40/40 respostas confirmadas.
- Excluídos textos exatos do banco v44 gerado (30 000) e do banco v42
  existente. No banco v44 completo, **9/20** casos novos têm chave
  projetada equivalente (zero textos exatos). Banco potencial não
  equivale a exposição dos dois adaptadores; não garante ausência de
  contaminação por pré-treino, outras fontes ou futuros shards. Holdout
  privado de avaliação, não admitido no treino; sementes e operandos não
  publicados. Não alterar o currículo ou gates automaticamente.
- Mesmo modelo base, tokenizer, limite de 16 tokens, greedy, batch=4,
  alternância pai/filho, mesmo percurso em Windows. A primeira admissão
  foi adiada (lock); a segunda obteve a lease existente em 12,828 s.
  Sem treino, serviço reiniciado ou alterações de produção.

## Resultado

| Métrica | Pai | Filho |
|---|---:|---:|
| Holdout independente novo | 5/20 | 5/20 |
| Holdout anterior de regressão | 5/20 | 5/20 |
| Erros numéricos no conjunto novo | 14 | 15 |
| Outros erros de formato no conjunto novo | 1 | 0 |
| Geração local total (40 respostas por adaptador) | 21,470 s | 20,515 s |
| Mediana batch de quatro | 2,782 s | 2,734 s |

Zero ganhos e zero regressões de correção em ambos os conjuntos.
No conjunto novo, ADD.B carry 2/2, SUB.B borrow 2/2, TST.B N 1/2,
restantes sete famílias 0/2 para ambos. No conjunto antigo, o pai
reproduziu os 5/20 anteriormente observados. Pico de memória GPU
1 702 453 760 bytes, carga conjunta 8,188 s.

**Hipótese de melhoria de pesos rejeitada neste holdout.** O ganho interno
de 10 pontos percentuais não transferiu. Alteração de formato não é
correção numérica. A diferença de duração é um só ensaio de geração
local, não prova benefício robusto nem latência Morpheus HTTP/TTFT.
Preservar ambos os artefactos experimentais, não promover nem repetir
este fingerprint.

## Testes e reprodução

8/8 controlos de linhagem aprovados em Windows e 8/8 em Linux
(execução direta isolada, não trabalho despachado pelo GRID).
Incluem adulteração de relatório, pai incorreto, artefacto alterado,
reutilização da shard, replay indevido e resultado de referência
incompatível. A variante pública que recebe sementes por argumento
reconstruiu **manifesto congelado integralmente idêntico** em diretório
temporário, sem repetir inferência. Compilação sintática Linux aprovada.

```sh
cd labs/competency-inherited-v44
python -m unittest -v test_lineage
python -m py_compile audit_inherited.py
```

O harness requer a árvore local autorizada com o gerador v44, o
avaliador independente, a referência C e os mecanismos de admissão
existentes. Preparar com `--seed` e `--prior-seeds` locais privados,
numa pasta nova; avaliar nesse mesmo manifesto congelado apenas
quando permitido. Nunca iniciar a avaliação se o fingerprint já tiver
resultado concluído. Não publicar os artefactos, JSON de avaliação,
dados locais ou sementes.

## Próxima prioridade

Não repetir treino generalista answer-only nem este candidato.
Retomar a comparação nativa do Morpheus pendente, exclusivamente com
admissão autorizada; depois isolar a competência de preservação dos
bits altos em MOVE.B (ou outra família com falha observada), com
subpassos verificados e regressões independentes. Considerar revisão
do critério de reutilização experimental em staging — não alterar
gates ativos até obter evidência.
