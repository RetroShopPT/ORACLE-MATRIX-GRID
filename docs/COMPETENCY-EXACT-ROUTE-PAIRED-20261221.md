# Morpheus — comparação nativa concluída: byte baixo (21-12-2026)

Continuação da hipótese da rota opt-in de `COMPETENCY-EXACT-ROUTE-20261221.md`.
A referência nativa originalmente adiada por duas vezes foi concluída em
staging, usando o mesmo handler HTTP existente, a mesma revisão do gateway,
o mesmo conjunto congelado e os seis pedidos pré-selecionados. Sem alterações
à produção, sem alterar gates ou locks existentes. A execução aguardou
uma janela natural segura; cada chamada respeitou a admissão nativa. Uma
tentativa de lançamento com o ambiente Python errado falhou no import de
psutil antes de executar qualquer pedido; corrigida usando o ambiente do
coordenador já existente, sem instalar dependências.

## Medição Windows

Loopback HTTP JSON, 3 palavras únicas × 2 representações (decimal e hex),
mesmo pedido e orçamento de 16 tokens, seis pares completos. Sem rede
externa, sem inferência adicional para os controlos. A rota original escolheu
Gemma 3 4B (`gemma3:4b`); a variante usa uma operação determinística
verificada (não é um modelo novo). Todos os pedidos tiveram HTTP 200.

| Indicador | Original, rota nativa | Rota opt-in determinística |
|---|---:|---:|
| Resposta decimal exata | 0/6 | 6/6 |
| Final por limite de tokens | 6/6 | 0/6 |
| Latência total P50 | 12 846,780 ms | 2,148 ms |
| Latência total P95 (nearest rank) | 64 028,002 ms | 19,284 ms |
| Melhoria/regressão individual | — | 6/0 |

Razão P50 = 5 980,81× neste percurso delimitado. O P95 com apenas seis
pares corresponde ao máximo observado; não é uma estimativa robusta da cauda.
O limite de 16 tokens faz parte da configuração testada: a referência
terminou por comprimento em todos os pedidos, não significa que Gemma
seja incapaz de resolver o problema com outro prompt ou orçamento.
A variante devolveu todos os resultados completos com stop.
O teste mede a operação exata e o percurso local completos,
não velocidade de geração do modelo, qualidade geral, iPhone, rede real
ou aprendizagem de pesos. A ordem foi referência seguida de candidato;
não é um ensaio aleatorizado de carga concorrente. TTFT nativa não medida
(JSON, não SSE). Não extrapolar o ganho para o resto do Morpheus.

Os três controlos HTTP existentes passaram: saudação, cálculo, proxy
não autorizado. Preservada a validação anterior de 48/48 JSON e 48/48 SSE;
essas chamadas anteriores não foram repetidas nem adicionadas a estes
seis pares. Os checkpoints de cada pedido foram gravados localmente,
sem guardar respostas textuais.

## Validador de evidência

`pair_report.py` valida pares pré-definidos e recusa duplicados, pedidos
não planeados, candidatos sem referência, latência não finita, HTTP
não-200 ou fallback nativo não concluído; não declara comparação completa
quando falta qualquer par ou o candidato não termina com stop. Reporta
ganhos/regressões por par e a incidência de limite de tokens.
Uma regra ingénua que filtra apenas HTTP 200 pode aceitar fallback como
referência: o teste correspondente verifica que apenas um de dois pares
é admitido e que a razão P50 completa fica indisponível. Isto é uma
regressão de evidência, não uma medição adicional de inferência.

`python -m unittest -v test_pair_report` — 9/9 Windows, 9/9 Linux, ficheiros
idênticos SHA-256. Linux executou testes diretos, não um job GRID; não mediu
inferência nem latência nativa. O validador aplicado aos checkpoints
reais confirmou 6/6 pares completos, sem faltas, ganhos 6, regressões 0,
e P50/P95 idênticos ao relatório do handler.

Gateway SHA-256: `9fa7c8c15ae8f3d51d6c16d2910513265f165b9c97422b380f8c824f81f8a1b7`.
Holdout SHA-256: `0ae9c9ca0c19de98659ab4254ea28c3d4db71966c86860f1b450356e7ded60c7`.
Relatório local SHA-256: `05e66dbca80c417f22a32633d52c84dc9a2bd8d33b11121912b92a77b04d11b9`.
Não publicar operandos, respostas, configurações privadas ou checkpoints
locais. Holdout exclusivamente avaliação.

## Limites e próximo passo

Rota continua somente experimental. Nenhum modelo promovido, nenhuma
versão aumentada, nenhuma alteração a produção ou ao coordenador. Não
repetir esta hipótese como se fosse treino. Antes de qualquer integração
de produção: ampliar controlos da gramática, integração e latência por
carga sem prejudicar pedidos interativos; manter fallback original.
Próxima hipótese distinta: diagnóstico MOVE.B do M68K (preservação de
bits superiores de Dn, flags corretas), com referência C e ARM64
independentes, decomposição vs direta, casos de avaliação disjuntos.
