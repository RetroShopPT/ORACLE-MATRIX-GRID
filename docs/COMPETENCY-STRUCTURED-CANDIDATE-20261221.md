# OLIE — primeiro candidato de supervisão estruturada (21-12-2026)

Continuação da avaliação por competências (PR #28, 8dd72f0).
Hipótese única: a supervisão explícita dos quatro campos do traço aritmético
M68K melhora a precisão do modelo, não apenas o formato.
Não representa a semântica fetch/prefetch/DBcc do processador.

## Experiência local no Windows

Modelo base Qwen2.5-Coder-1.5B-Instruct, revisão
83c0546c452cd88e9908dcfa0968418d5e3da467, NF4 4-bit; LoRA q_proj/v_proj,
r=8, alpha=16, dropout=0, AdamW lr=0,0002, um epoch, microbatch=2.
30 exemplos sintéticos com traço completo já verificado contra C independente.
Máscara de perda apenas sobre a resposta (691 tokens supervisionados);
1 089 536 parâmetros treináveis; 15/15 atualizações do otimizador.
Lease existente adquirido; 14,875 s de treino; 3 101 466 112 bytes de pico
de memória CUDA atribuída. Loss do primeiro/último microbatch 1,1471/0,5319:
não é uma comparação no mesmo lote nem evidência de generalização.
O conjunto de validação de 10 e o holdout de 20 permaneceram separados.
A comparação desativa/ativa o mesmo adaptador, mesmo tokenizer, quantização,
greedy, batch=4, 32 tokens de geração e prompt estruturado idêntico,
ordem alternada por lote. Sem ajuste após ver o holdout.

| Métrica | Base | Candidato |
|---|---:|---:|
| Validação: formato correto | 6/10 | 10/10 |
| Validação: traço e resultado certos | 0/10 | 0/10 |
| Holdout: formato correto | 10/20 | 20/20 |
| Holdout: byte baixo certo | 0/20 | 1/20 |
| Holdout: deslocamento certo | 0/20 | 1/20 |
| Holdout: soma certa | 1/20 | 1/20 |
| Holdout: traço/resultado certos | 0/20 | 1/20 |
| Holdout: regressões emparelhadas do traço/resultado | — | 0 |
| Holdout: geração total | 31,687 s | 27,922 s |
| Holdout: mediana por batch | 6,359 s | 5,172 s |
| Holdout independente anterior, resposta direta | 1/20 | 1/20 |
| Holdout anterior: regressões emparelhadas | — | 0 |
| Holdout anterior: geração total | 11,688 s | 12,672 s |

As latências são da geração local em batches, não TTFT, HTTP, nem P95
do Morpheus. A diminuição observada em formato estruturado não demonstra
um ganho de latência geral: no percurso direto houve aumento.

## Decisão

REJEITADO. O critério pré-definido para revisão experimental era pelo menos
3 ganhos em 20 casos tanto no traço como no resultado, sem regressões
em ambos e sem regressões no holdout direto anterior.
Houve um acerto novo, insuficiente para aceitar o candidato.
Formato correto não é precisão. Entre as respostas bem formatadas do
candidato no holdout, 19/20 falharam primeiro na extração do byte baixo;
não se pode inferir causalidade a partir de uma única experiência.
A próxima hipótese deve isolar apenas esta operação e comparar a capacidade
de extrair o byte baixo em representação decimal e hexadecimal, controlando
formato, orçamento e holdout disjunto. Não repetir o treino conjunto nem
treinar sobre os casos de avaliação. A proveniência foi auditada no banco v42,
prática M68K e dois holdouts anteriores; não garante ausência em outros
corpora/pré-treino. Nenhum adaptador rejeitado foi persistido.
Nenhuma versão, promoção, merge, alteração de routing ou de currículo ativo.

## Código e testes

14/14 grupos de teste em Windows e 14/14 em Linux (execução direta isolada,
não despacho pelo GRID). Inclui os cinco grupos anteriores e nove novos
de máscara de supervisão, padding, alinhamento e transições emparelhadas.
O núcleo público de treino é extraído do ensaio executado, com parâmetros
de integração em vez de caminhos e ficheiros locais. Os auxiliares extraídos
e métricas foram testados em ambos os nós; o ciclo GPU executou a versão
local equivalente antes desta extração, não uma segunda execução do núcleo.
O wrapper local de admissão/proveniência, exemplos, holdouts e artefactos
privados não são publicados. Não executar o núcleo sem a lease/gates reais.
