# OpenFrogNano: qualificação estática do conversor de texto (25-12-2026)

Hipótese única: a alteração de Transformers do lock de referência (4.57.6)
para a alternativa de metadados (5.27.1) não pode ser aprovada apenas por
existirem os nomes dos métodos. Este ensaio não instala nem importa
Transformers, não lê pesos, não usa dados de treino ou avaliação e não
executa o conversor. Usa exclusivamente fontes públicas, fixadas por
commit e identidade Git blob, e AST de Python.

## Mesmo percurso e resultado

- Modelo oficial Tiiny/OpenFrogNano-4B, revisão
  `6d2660ad59487fbbef8dcf4d04ddcfb427e0f2af`: arquitetura
  `Qwen3_5ForConditionalGeneration`, tokenizer declarado
  `Qwen2Tokenizer`, vocabulário de configuração 248320.
- Conversor llama.cpp b13368, commit
  `7b923e60af99239b876f33c192b736623ab573cf`: caminho textual
  `Qwen3_5TextModel -> TextModel.set_vocab -> _set_vocab_gpt2 ->
  get_vocab_base`, além de `get_vocab_base_pre` e
  `ModelBase.load_hparams`. O último contém fallback para JSON bruto
  perante exceção de AutoConfig.
- 16 fontes e 2 metadados, 1 232 082 bytes, identidades Git blob
  confirmadas; aquisição 5,067870 s e análise 0,436247 s no Windows.
- 10/10 formas de chamada sintaticamente compatíveis em cada versão,
  assumindo as classes do percurso estático. Isto não valida importação,
  backend, resultado das chamadas nem a configuração efetiva.
- Na referência, a ramificação fast do tokenizer declarado aponta a
  `Qwen2TokenizerFast`; não existe registo de configuração `qwen3_5`
  (fallback JSON do conversor é relevante). Na alternativa, a ramificação
  de correção de classe associada a `qwen3_5` aponta a
  `Qwen3_5Tokenizer` caso a resolução de configuração tenha êxito;
  `Qwen3_5Config` está registada. Os backends são diferentes.
- Seis **chamadas** têm corpo AST diferente: carregamento do tokenizer
  e configuração, serialização da configuração, decode e as duas
  formas de chamada de encode (o mesmo método). Quatro não têm
  diferença de corpo. O valor por omissão de add_special_tokens é
  True em ambas. Identidade de corpo não implica identidade semântica;
  diferença de corpo também não prova uma falha funcional.

A referência simplificada que só verifica assinaturas aceitaria esta
alteração; a verificação de classes, registo de configuração e corpos
exige revisão antes do runtime. A política nunca autoriza declarar
equivalência estática como prova de equivalência runtime.

## Regressões

`python -B -m unittest -v test_converter_static_contract.py`: 11/11
Windows (0,010 s) e 11/11 executor independente (0,034 s). As 64
combinações sintéticas de seis alterações avaliam somente deteção
de necessidade de revisão, não qualidade do modelo. Baseline 33/64
decisões corretas (31 falsos negativos), candidato 64/64 (0 falsos
negativos). No executor independente, as 84 regressões de preflight
anterior deram 81 aprovadas e 3 skips dependentes de Windows; não
constituem ensaio integral da produção. As 16 identidades de código
e o resultado de resolução das classes foram também confirmados
independentemente por leitura do GitHub e AST.

Reprodução do testemunho público: `python -B converter_static_contract.py`.
Falhar perante identidade, forma ou ramificação inesperada.
Sem descarregamento de pesos ou wheels, sem instalação, sem promoção.

## Limites e próximo passo

A diferença encontrada é um risco verificável de mudança de percurso,
não uma medição de tokens ou precisão, nem prova de incompatibilidade
runtime. Permanecem pendentes: origem e licença dos transitivos
alternativos (10 pendências), os outros pins diretos (torch e protobuf),
teste isolado da conversão após clearance, e comparação de IDs de
tokens, hash de pretokenização, roundtrip, configuração serializada e
saída GGUF para as duas versões. Não instalar antes de proveniência,
licença e integridade aprovadas. Confirmar gate/lease e recursos antes
de executar qualquer avaliação.
