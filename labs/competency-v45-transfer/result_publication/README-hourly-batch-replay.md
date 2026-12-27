# Recuperação experimental de uma publicação interrompida de várias horas

**Hipótese:** no percurso anterior de recuperação por lote, a publicação guardava um plano imutável, verificava que os destinos não existiam e escrevia feedback, auditoria e horas em sequência. Se o processo parasse depois de publicar apenas um prefixo, repetir o mesmo percurso recusava os destinos existentes; reconstruir o plano de fontes mutáveis não demonstraria continuidade. O mecanismo anterior `hourly_bundle` tratava uma hora, não este plano partilhado de várias horas.

O novo leitor experimental `resume_batch` não volta a ler os reports de treino nem a reconstruir o plano. Exige o plano canónico imutável, fixado por um SHA-256 independente (não calculado pelo próprio plano no momento da retoma), o checkpoint imediatamente anterior com digest independente, diretórios locais de confiança e posse dos leases existentes. Valida a cadeia feedback → auditoria → horas UTC consecutivas, os contadores anteriores e os hashes de cada elo. Antes de escrever, confirma todos os destinos existentes: só aceita um prefixo contíguo com igualdade de bytes. Um conflito, uma lacuna, uma ligação de ficheiro ou um checkpoint errado impede a retoma; nenhum destino é substituído. Depois publica apenas o sufixo em falta, pelo mecanismo write-once com fsync e hard link, e verifica a leitura final.

Não é uma transação atómica de vários ficheiros, uma garantia de durabilidade perante perda de energia, uma defesa contra escritores hostis ou autorização para contornar os leases. A recusa cooperativa entre operações conserva qualquer prefixo publicado; não preempta I/O síncrono. As origens permanecem privadas. O chamador deve preservar o plano e os seus pins em registos separados e confiáveis; uma cadeia válida não prova que o conteúdo do plano veio efetivamente de um treino observado.

## Referência e comparação

Base: PR #68, commit `45e7fc030d0ae44dcc783d3625546be4c1a1da70`, dependências `hourly_bundle.py` e `publish_once.py` confirmadas por SHA-256. A referência experimental reproduz a regra de publicação do lote existente (recusar destinos já existentes, publicar cada artefacto uma vez e verificar os hashes); não é uma execução de produção. Fixture original sintética: quatro horas UTC, seis artefactos (feedback + auditoria + quatro horas), plano e checkpoint anterior preparados nos dois braços. Prefixos de zero a seis artefactos já presentes, 15 rondas alternadas por braço e por prefixo (105 tentativas por braço).

| Artefactos já presentes | Referência: verificações completas | Candidato: verificações completas | Escritas novas do candidato |
|---:|---:|---:|---:|
| 0 | 15/15 | 15/15 | 6 |
| 1 | 0/15 | 15/15 | 5 |
| 2 | 0/15 | 15/15 | 4 |
| 3 | 0/15 | 15/15 | 3 |
| 4 | 0/15 | 15/15 | 2 |
| 5 | 0/15 | 15/15 | 1 |
| 6 | 0/15 | 15/15 | 0 |

Nos cinco estados verdadeiramente parciais (1–5), a referência recusou 75/75 e o candidato concluiu/verificou 75/75. O estado 6 já estava completo, mas o percurso anterior não o verificava como retoma. Todos os artefactos previamente existentes conservaram bytes, identidade e mtime. Com zero prefixo, P50/P95 normal de 0,414/0,695 ms → 1,542/2,270 ms. Com três já publicados, a referência recusou em 0,005/0,007 ms, enquanto o candidato publicou três e verificou os seis em 1,191/1,728 ms. Não é uma aceleração: o trabalho e a segurança de validação são diferentes. As medições incluem fsync das novas publicações, não leitura de treino, preparação da fixture, despacho GRID ou latência de inferência; realizadas num ambiente isolado Linux x86_64/Python 3.12.16.

137 testes selecionados: 136 aprovados, 1 ignorado por exigir Windows nativo, 11 novos testes. Incluem cada prefixo, recusa de conflitos e órfãos, pins inválidos, encadeamento/contadores errados, plano não canónico, guardas antes e após escrita e links. Um processo filho terminou realmente por exit 79 depois do terceiro artefacto; um novo processo adotou os três e publicou os três restantes. Não há retoma real do histórico privado neste ensaio.

## Exercício e contraexemplos

- Dado um plano fixado e feedback/auditoria/primeira hora idênticos, determine as únicas três escritas autorizadas. Verifique a identidade de cada artefacto antes e após retoma.
- Contraexemplo: feedback e a terceira hora existem, ignorando a auditoria e as duas primeiras horas. Mesmo que os bytes da terceira hora coincidam, o estado não é um prefixo; recusar sem escrever.
- Contraexemplo: o plano é canónico, mas o digest independente do checkpoint anterior difere. Não reconstruir o plano nem inferir os dados das horas.

Próximo passo: qualificar nativamente em staging com lease existente, verificar compatibilidade com um plano privado imutável real **apenas se este tiver sido publicado e independentemente pinado**. Não criar um plano a partir de uma recusa de lease. Sem alterações de produção, gates, estratégia, promoção, versão ou cadência. Rollback: manter o driver anterior; nenhum estado ativo foi alterado.
