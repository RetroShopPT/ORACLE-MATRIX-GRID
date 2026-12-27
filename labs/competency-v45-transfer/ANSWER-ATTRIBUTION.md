# Atribuição da correção ao terminador (experiência)

Hipótese: a contagem de transições exatas do prefixo e o score estrito
agregado não permitem saber quantos ganhos de resposta correta coincidiram
com a mesma sequência antes do EOS de chat. Dois históricos sintéticos
indistinguíveis pelo relatório anterior têm, em cada caso, 1 transição exata
e 1 ganho de score; num, o ganho ocorre na transição exata; no outro, não.
A igualdade de prefixos também pode corresponder a uma resposta incorreta.

A opção **answer_attribution=True**, exigindo paired=True, acrescenta seis
contagens exclusivas por família. Distingue transições exatas corretas e
incorretas de outros ganhos, regressões, ambos corretos e nenhum correto.
Verifica a soma, a concordância com o score estrito e as transições já
existentes. Não reclassifica o baseline incompleto, não calcula um score
semântico permissivo, não altera a terminação, a seleção de modelo,
as regras de aceitação ou a política de produção. Transição exata correta
é uma observação de tokens e score, não prova causalidade nem aprendizagem.
O callback de geração continua a receber apenas prompts e tickets,
não respostas esperadas; um produtor não fidedigno pode trocar payloads.

## Testes independentes (27/12)

- 85/85 testes Python, incluindo regressões da cadeia.
- 84 pares de fixtures sintéticas (42 por família), referência tabular
  independente; equivalência de todos os campos antigos.
- 2 pares de históricos indistinguíveis pelo relatório anterior,
  um por cada label binária; o novo campo separa o ganho exato do outro.
- 324 operandos únicos de ADD.W sintético, C11 compilado vs desigualdade
  de subtração em Python, 0 divergências incl. metades altas distintas.
  Aplicadas as duas variantes de histórico à label verificada em cada
  caso; isto é uma regressão de instrumentação, não emulação de 68000,
  execução ARM64 nativa ou holdout de um modelo.
- 160 repetições alternadas por braço dos mesmos 84 pares:
  P50 3,093098 → 3,073538 ms; P95 5,755899 → 6,294408 ms (opção desligada/ligada).
  Comparação adicional com o ficheiro pai real pinado, no mesmo percurso,
  P50 2,929612 → 2,758074 ms; P95 5,345140 → 4,874673 ms, 160 por braço.
  Reprodução: python bench_answer_attribution.py --parent <fonte do pai>.
  Variabilidade observada; a comparação desligado/ligado piorou no P95.
  Inclui o caminho de scoring simulado, não geração; não se declara
  aceleração ou ganho de latência do Morpheus.

Executado num ambiente isolado de desenvolvimento Linux x86_64, não
num nó GRID. Os fixtures são públicos para regressão de código, não
treino nem avaliação independente de pesos. Não houve inferência,
treino, promoção, deploy ou mudança de versão. Próximo: validar um
holdout privado novo, congelado, separado de corpora e testes anteriores
(por identidade e semântica quando verificável), e fazer a comparação
EOS emparelhada real sob os leases e margens existentes. Se não existir
clearance dos dados ou margem, não iniciar avaliação.
