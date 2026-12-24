# MOVE.B — execução determinística tipada no Morpheus (22-12-2026)

Hipótese única: expandir a rota experimental do byte baixo a um caso
estritamente tipado de MC68000 MOVE.B D1,D0 (registo direto), sem
alterar o runtime Faithful nem o gateway instalado.

## Implementação e contraexemplos

- Gramática completa, ASCII, registos D0/D1 hex de 32 bits e CCR
  explícito de 5 bits. Preserva D0[31:8], copia D1[7:0]; CCR preserva
  X, define N/Z pelo byte e limpa V/C. Não aceita MOVE.W, MOVEA,
  endereçamento memória, inversão de operandos, largura excessiva,
  CCR > 31, Unicode semelhante, histórico ou instruções adicionais.
- Restrição ao modelo auto do Windows no Handler isolado, apenas
  mensagem de utilizador, orçamento inteiro 24–512, sem parâmetros
  desconhecidos, flag de stream booleana, gate fornecido pelo chamador.
  Em incompatibilidade devolve controlo à rota prévia, não inventa
  resultado. O wrapper baixo-byte permanece inalterado.
- Nenhuma alteração à produção; opt-in só no processo de teste
  loopback, terminado depois do ensaio.

## Evidência independente

6/6 testes de unidade em **cada** Windows, Linux e Mac ARM64 (AC, margem
observada). Referência C compilada e executada em cada máquina:
8192 combinações byte × CCR em cada nó, iguais em todos; 8192 casos
sintéticos únicos, não 24576 exemplos novos. Windows também 16/16
do holdout congelado `8ddbaeb986cfe2b2b38cde15890623090d3dc6b9e2683e3b4e60b692b0bd60ae`.
O conjunto continua evaluation-only, não admitido. A interseção por
chaves reconhecidas é zero (ver auditorias anteriores, limitação
59500 linhas v42 não reconhecidas). Não se alteraram as filas.
A referência C usa divisão/resto, independente da máscara do wrapper.
Testes Linux/Mac diretos, não jobs expedidos pelo GRID; C ARM64 nativo
não prova um novo backend Faithful.

## Transporte pelo Handler real, em staging

Gateway SHA-256 `9fa7c8c15ae8f3d51d6c16d2910513265f165b9c97422b380f8c824f81f8a1b7`.
Mesmo conjunto de 16 estados, pedidos idênticos por representação,
max_tokens=24, loopback HTTP JSON/SSE. Antes: wrapper byte baixo não
reconhece MOVE.B e encaminha 32/32 ao sentinel. Depois: nenhum fallback,
32/32 respostas completas corretas (16 estados únicos, duas representações).
9/9 controlos HTTP, incluindo rejeição de forward não autorizado,
continuidade do byte baixo e gate desligado.

| Percurso candidato | Correto | P50 total | P95 total | Primeiro conteúdo P50 | P95 |
|---|---:|---:|---:|---:|---:|
| JSON | 16/16 | 1,506 ms | 22,213 ms | n/a | n/a |
| SSE | 16/16 | 1,599 ms | 1,774 ms | 1,441 ms | 1,607 ms |

A comparação anterior dos modelos isolados Qwen2.5 e Qwen3 deu 0/16
cada. Os 16/16 atuais são **precisão da ferramenta**, não aprendizagem
de pesos; o sentinel não é baseline de precisão/latência de inferência.
O baseline nativo Morpheus nas três posições pré-fixadas 0,7,15 (JSON)
foi adiado pela preflight de lock/recurso existente
(`worker_or_resource_gate_unavailable`, 45 s de espera). 0/3
pares concluídos, não 0/3 respostas corretas. Sem comparação de
latência nativa, melhoria de produção, ou TTFT pelo iPhone demonstrada.
SSE entrega resposta determinística completa, não geração token a token.

## Reprodução

Na pasta isolada copiar `move_byte.py`, `reference.c` da pasta
`labs/competency-move-byte` e `exact_low_byte_route.py` da pasta
`labs/competency-exact-route`. Usar:
- `python -m unittest -v test_exact_move_byte_route`
- `python differential.py --cc cc` (opcionalmente `--manifest`
  apontado ao manifesto privado preexistente e não publicável).
- `python http_move_shadow.py --root ROOT --manifest MANIFEST [--native]`
  apenas no ambiente local existente, um ensaio por pasta. Usa Handler
  e gates instalados, não cria coordenador ou serviço permanente.
  A opção nativa usa a admissão do router original, nunca altera locks.
  O script não grava respostas, entradas nem seeds.

## Próxima hipótese

Retomar apenas os 3 pares nativos pendentes, sem repetir os 32 ensaios
determinísticos; mesmo hash de gateway e holdout, mesma admissão,
sem intervenção nos locks nem baseline inventado. Depois medir
regressões do percurso e retomar ARM64/NEO68K e routing conforme
evidência. Preservar PR #14 Faithful, DBcc e XTREME. Nenhum merge,
promoção, treino ou alteração de versão.
