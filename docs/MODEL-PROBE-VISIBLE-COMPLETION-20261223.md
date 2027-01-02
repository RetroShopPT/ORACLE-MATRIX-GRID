# Avaliação: resposta final visível vs. terminação do fluxo — 23/12/2026

## Hipótese única

Antes de comparar modelos de raciocínio com um modelo instruct, distinguir
uma terminação `stop` de uma resposta final não vazia. A API de chat do
Ollama separa `message.thinking` de `message.content`:
https://docs.ollama.com/capabilities/thinking e
https://docs.ollama.com/capabilities/streaming (consultadas em 23/12/2026).
A documentação atual é referência para o contrato sintético, não confirmação
do comportamento da revisão local de DeepSeek.

O probe já ignora thinking para a resposta e mede TTFT a partir de content,
mas `complete` significa apenas fluxo terminal com stop. Um fluxo que
contenha só raciocínio, ou apenas espaços em content, pode terminar
normalmente sem entregar resposta ao utilizador. Não se deve confundir
isso com completude da resposta. O diagnóstico existente `empty` preserva
a informação necessária sem guardar texto privado.

## Alteração isolada, compatível

O comparador acrescenta `final_answer_coverage`: visible_stop, empty_stop,
non_stop, unknown, por domínio; delta de cobertura apenas se todos os
diagnósticos forem conhecidos; P50/P95 emparelhados apenas sobre respostas
visíveis de ambos os modelos e uma única sessão válida. O contrato de
comparabilidade, o gerador, as pontuações originais, o checkpoint e o
protocolo de inferência permanecem inalterados. Uma resposta visível
pode continuar incorreta. Diagnóstico ausente ou contraditório não é
tratado como entrega confirmada.

## Teste sintético

Mesmo percurso de probe simulado com 24 casos públicos gerados;
sem modelos, sem treino, sem dados de avaliação privados.

| Evidência | Referência | Candidato de teste |
|---|---:|---:|
| Terminações stop (métrica histórica) | 24 | 23 |
| Respostas finais visíveis | 24 | 21 |
| Stop sem resposta final (thinking ou espaços) | 0 | 2 |
| Terminação por limite | 0 | 1 |
| Exatas | 24 | 21 |
| Pares elegíveis para latência histórica | 23 | 23 |
| Pares elegíveis para latência de resposta visível | sem métrica | 21 |

O comparador anterior não disponibilizava esta métrica: 0/4 novos testes
passavam (campo ausente). Depois: 4/4. Regressão integral: 102/102 antes,
106/106 depois, Python 3.12.16 em sandbox isolado. Oito grupos de
autoteste do comparador também aprovados. Os tempos dos mocks não são
latência de inferência.

## Estado real

A referência histórica model-only Qwen tem 4/24 respostas exatas e 24
terminações stop; leitura de diagnósticos existentes confirma 24/24
respostas finais não vazias (20 wrong_integer, 4 exact). Não houve nova
inferência nem mudança de pontuação.

DeepSeek-R1 8B Q4_K_M: catálogo local observado, ainda sem verificação
integral de payload nesta iteração. O preflight bloqueou a avaliação
antes de adquirir lease ou enviar pedidos devido a atividade interativa
recente. A tentativa de teste adicional em staging Windows encontrou
lease indisponível; não foi instalado nem executado nesse nó. Não há
pontuação DeepSeek nem comparação real, nem mudança de routing, modelo,
gate ou versões. Linux com armazenamento degradado não recebeu trabalho;
Mac sem elegibilidade integral comprovada não recebeu trabalho.

## Seguinte

Continuar a candidatura DeepSeek no próximo ciclo elegível com identidade
de payload integral, suite congelada, lease e gates existentes; reportar
também cobertura de resposta final, sem alterar a geração. Não repetir
Llama nas condições de timeout anteriores. Não promover modelos com base
em testes sintéticos.
