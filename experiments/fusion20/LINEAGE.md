# Proveniência de adaptadores OLIE — experiência 21/12/2026

**Hipótese única:** explicitar a origem de cada adaptador evita que um candidato herdado seja confundido com um modelo base recém-treinado. Isto não modifica a seleção, os valores de avaliação, o treino ou a promoção.

## Referência e comparação

- Leitura de relatórios concluídos no Windows: 17 candidatos aceites experimentalmente, dos quais 7 herdados e 10 marcados como frescos. Nenhum dos 17 tinha uma cadeia explícita de proveniência. Todos foram classificados como `legacy_unknown`, sem inferir ascendência por datas.
- 17/17 capturas duplas de ficheiros estáveis; média 61,142 ms, máximo 90,309 ms para duas capturas (tempo de hashing e I/O local, não latência do Morpheus).
- A nova estrutura regista o modo fresco/herdado, o identificador lógico do parente, SHA-256 do relatório, pesos e configuração do adaptador; o candidato aceite guarda também os hashes dos seus artefactos. Ligações incompletas, inconsistentes ou alteradas não são verificadas. Falhas de metadados não alteram a decisão de treino.
- 15/15 testes em Windows: 12 de cadeia de proveniência e três de integração sintética, incluindo comparação do mesmo percurso fresco/herdado/recusado com e sem metadados. O primeiro ensaio de integração tinha um mock com assinatura incorreta; corrigido e repetido. Compilação real do worker e rejeição de reaplicação aprovadas.

## Instalação reversível e execução real

Alteração exclusivamente no worker experimental especializado, sob o lock XLD existente e as proteções de pausa, prioridade interativa e recursos. Cópia byte a byte do worker anterior retida; nenhuma alteração aos modelos de produção nem ao serviço de inferência. A admissão ocorreu naturalmente, após 34 tentativas, sem parar treinos.

A primeira execução programada posterior concluiu um lote Verilog v47 com 80 exercícios de treino, 40 passos do otimizador, validação 2/10 → 2/10, teste 0/10 → 0/10, 0 regressões e 82,41 s. Registou `schema=1, mode=fresh`, diagnósticos existentes e decisão de não aceitar/não promover. A execução anterior Verilog v47 comparável em volume demorou 80,48 s, mas utilizou outro lote: não é uma comparação A/B de latência. Nenhum ganho de precisão ou velocidade demonstrado. A primeira cadeia herdada efetiva permanece por observar.

## Prática e coordenação

Os dois lotes de prática M68K/ARM64 permanecem com 30 linhas cada, apenas para prática. O último ciclo de dez minutos verificou 60/60 com ferramentas, sem treino nem arquivo. Não foram incorporados na avaliação deste ciclo. A simulação NATS voltou a indicar sucesso, recuperação e rejeição de duplicado tardio; não prova aprendizagem.

A tarefa de evolução continua no modo interativo/IgnoreNew, com a limitação de dependência da sessão por validar. Não foi criado um segundo agendador, não houve reinício, promoção, fusão de PR ou alteração de versão.

## Próxima verificação

Observar uma execução naturalmente herdada, validar a cadeia e separar conjuntos de treino/validação/teste por projeção de entradas e ascendente de adaptador, antes de avaliar o ganho de generalização. Uma cadeia de hashes válida comprova integridade de artefactos, não prova ausência de sobreposição de dados, precisão ou aprendizagem. Não reconstruir o passado com heurísticas.
