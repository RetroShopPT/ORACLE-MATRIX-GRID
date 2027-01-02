# NEO: auditoria cronológica da linhagem M68K v44 (24/12/2026)

Hipótese única: auditar só o shard atual não deteta exposição prévia
dos operandos num adapter herdado. Uma verificação de linhagem por hashes
não substitui a comparação dos dados de todas as gerações.

## Método e resultados

- O diagnóstico lê uma cadeia previamente verificada, regenera os splits
  com verificação de fingerprints e compara as mesmas linhas-alvo. Se a
  projeção for desconhecida, o diagnóstico falha em vez de declarar zero.
- Referência: treino do shard atual contra validação/teste atuais.
  Candidato: união do treino de todas as gerações até à atual contra
  os mesmos alvos; avalia também validação/teste anteriores contra treino
  posterior e reutilização de avaliações, separadamente.
- Testes de regressão: 33/33 (11 novos, mais 22 de linhagem existente),
  incluindo exposição projetada invisível ao baseline, duplicados,
  reutilização de teste/validação e rejeição de relatório/split inválido.
- Auditoria real, só leitura no Windows, de uma linhagem experimental
  sintética de sete gerações: sete relatórios e 14 artefactos comparados
  com as referências de hash; 700 linhas regeneradas e verificadas
  (560 treino, 70 validação, 70 teste). 560 textos de treino distintos,
  555 chaves projetadas distintas. Não são 560 competências dominadas.
- Na geração atual a cobertura do treino de referência passa de 80 para
  560 apresentações para os mesmos 10 casos de validação e 10 de teste:
  0/10 e 0/10 interseções exatas/projetadas, tanto no baseline como no
  candidato. Nas sete gerações, 0/70 validações e 0/70 testes coincidem
  com treino acumulado; nenhuma interseção detetada com avaliações
  anteriores pelos critérios usados. As cinco apresentações de treino
  não únicas por projeção não são contaminação de teste.
- Tempo observado numa execução Windows: ~94 ms para verificar a cadeia
  e ~31 ms para regenerar e analisar os splits. Cache de ficheiros
  possivelmente quente; não representa latência de inferência nem
  ganhos de velocidade.

## Limites e próximo passo

A projeção é específica da gramática reconhecida; não prova ausência de
contaminação semântica geral, de pré-treino ou de corpora externos.
A auditoria não avalia o modelo nem decide admissão. É possível uma
interseção com conjuntos externos não incluídos nesta cadeia. Preservar
os holdouts independentes anteriores e a prática; construir novo holdout
disjunto e verificar todos os hashes e referências antes de avaliar o
adapter, apenas com lease e recursos autorizados. Os resultados internos
não justificam substituir modelos. Sem alteração de produção, de gates,
de versão ou de pesos. Retirar estes três ficheiros da branch reverte
inteiramente a mudança experimental.
