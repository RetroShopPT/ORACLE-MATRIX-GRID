# Evidência do ponto de falha de aquisição (experimental)

O mesmo `errno=EACCES` pode resultar de pontos distintos da aquisição. O
classificador anterior conserva o errno/winerror e não inventa um proprietário;
este complemento identifica **o ponto de execução observado**, quando o
chamador possui a função e um mapa de linhas revisto e pinado por hash. O estado
continua indisponível: nunca interpreta um ponto de execução como diagnóstico
de ACL, processo concorrente, lock órfão ou autorização para repetir.

A função só examina o traceback de um OSError já capturado. Exige identidade do
objeto de código, linha válida e uma única ocorrência. Retorna uma das quatro
categorias fixas ou `unknown`; não devolve caminho, argumentos, mensagem da
exceção nem frames. O mapa é uma entrada de confiança: confirmar a revisão
exata do código antes de usar; se a função, a revisão ou o mapa não forem
conhecidos, não inferir a fase. Não altera o mecanismo de lock nem o tratamento
de erro da PR anterior.

## Validação

- Mesmas cinco exceções sintéticas, todas EACCES, com pontos de execução
  diferentes: referência sem mapa 0/4 fases identificadas; complemento 4/4;
  o caso não mapeado continua desconhecido.
- 120 pares alternados: P50/P95 por cinco registos em lease-phase-evidence-result.json.
  O custo adicional é de diagnóstico, não aceleração.
- 91/91 testes de regressão na árvore experimental, incluindo seis novos;
  wrapper anterior testado com `LeaseUnavailable.__context__`. Sem retentativa
  ou execução do corpo em caso de falha.
- Python 3.12.16; testes sintéticos em Linux x86_64. Não se demonstrou
  classificação de uma falha nativa Windows neste ensaio.

Nenhuma alteração de produção, cadência, gate, treino, metadados de locks,
privilégios ou modelos. Não publicar o traceback, os mapas internos pinados
ou os registos reais. O diagnóstico é passivo; se a aquisição tiver sucesso,
não existe uma exceção para classificar.
