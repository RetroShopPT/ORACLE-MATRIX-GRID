# NEO: viabilidade de holdout M68K v44 disjunto do banco (24/12/2026)

Hipótese: a exclusão por texto não impede exposição por operandos
projetados; num domínio finito o banco pode esgotar a própria quota.
Não confundir exposição de um adapter com o banco que prevê exposições
futuras. Esta é uma auditoria experimental, não uma alteração aos gates.

## Evidência comparável

- Linhagem experimental mais recente: oito gerações e 16 artefactos
  verificados por hash antes da regeneração de 800 linhas sintéticas
  (640 treino, 80 validação, 80 teste; 623 chaves de treino distintas).
- No último shard, treino atual contra validação/teste atuais:
  0/10 interseções exatas e 0/10 projetadas em ambos. Com treino
  acumulado (mesmos alvos), 4/10 validações e 4/10 testes coincidem por
  projeção com o treino ancestral; zero coincidências exatas.
  Uma comparação direta independente, por aritmética dos campos,
  identificou uma em cada família TST.B, EXT.W, MOVE.L (primeiro byte)
  e ROL.B. Logo a métrica interna não demonstra ganho independente.
- A seleção antiga de 20 casos (2 por família) já medida tinha zero
  coincidências textuais com o banco gerado. A auditoria repete esse
  percurso com os mesmos casos: 8/20 coincidências por projeção.
  O banco tem 30 000 textos distintos e 18 897 chaves projetadas.
- As quatro famílias acima têm domínio projetado de 256 chaves cada,
  sob a gramática revista. O banco contém 256/256 em cada uma;
  a enumeração aritmética independente confirmou a cobertura. A quota
  estrita de dois casos novos por família, disjuntos de todo o banco,
  é impossível; nem reamostragem nem um novo seed resolvem isto.
- Um dos 20 casos anteriores hoje coincide por projeção com treino
  real da linhagem mais recente; não o reutilizar como teste independente
  deste adapter. Os 18 casos de regressão anteriores não tiveram
  interseção detetada com os splits desta linhagem. São regressão, não
  casos inéditos, e não autorizam avaliação isoladamente.
- 53/53 testes Python (11 novos, 42 existentes). A auditoria de banco
  demorou cerca de 796 ms numa execução Windows; a verificação de
  hashes 154 ms, a auditoria de linhagem 42 ms. Não é medição de
  inferência, ganho de velocidade ou aprendizagem de pesos.

## Decisão

O diagnóstico recusa concluir que o conjunto passa a condição estrita
e não devolve um conjunto reduzido. Para avaliação futura, propor em
staging reservar domínios de operandos antes de gerar o banco e isolar
treino/validação/teste entre gerações, com revisão das famílias e
referência independente. Outra possibilidade é um benchmark de
transferência com tarefas diferentes e escopo explicitamente novo;
não comparar denominadores distintos como se fossem a mesma métrica.

Um novo esquema ativo de treino ou quota exige decisão explícita,
validação e rollback. Não alterar modelos, dados, bancos ou gates.
A prova é da gramática específica destas perguntas, não de ausência
de contaminação por corpora externos ou pré-treino. Não se realizou
nova avaliação do modelo ou treino. Nenhuma promoção; manter pedidos
de remediação e holdouts intactos. Reverter os três ficheiros da
branch elimina a mudança experimental.
