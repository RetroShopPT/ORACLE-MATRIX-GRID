# OpenFrogNano: qualificação do contrato Protobuf/SentencePiece (25-12-2026)

Hipótese única: a presença do pacote e da classe DecodeError não basta
para qualificar a resolução do conversor de texto llama.cpp b13368.
Comparação estática do lock de referência (Protobuf 4.25.9,
Transformers 4.57.6) com a alternativa (Protobuf 7.37.1,
Transformers 5.27.1). Ambos os locks registam o mesmo artefacto
SentencePiece 0.2.3 cp312 Windows amd64. Sem descarregar wheels,
pesos ou datasets, sem executar código upstream ou o conversor.

## Evidência do bloqueio concreto

- 14 fontes públicas verificadas por Git blob, 970 038 bytes. Os
  commits de Transformers/Protobuf e o tag SentencePiece v0.2.3
  (conteúdo fixado pelo blob) estão no manifesto em código.
- Ambos os Transformers selecionam **primeiro** o módulo gerado
  SentencePiece se o pacote estiver disponível. Não tentam o
  módulo gerado de fallback de Transformers caso esse import falhe.
- O módulo gerado no tag SentencePiece v0.2.3 declara versão
  **7.36.1**, importando runtime_version e chamando o validador.
  O ficheiro runtime_version.py não foi encontrado (HTTP 404) no
  commit Protobuf v25.9 do lock de referência. Isto é evidência
  negativa na fonte, não inspeção nem importação do wheel.
- A fonte Protobuf v37.1 expõe esse módulo, versão 7.37.1. A
  comparação de versão/domínio do seu validador é compatível
  estaticamente com o requisito 7.36.1 no domínio PUBLIC.
  O preflight recusa a opção de contornar a verificação de versão.
- O fallback gerado de Transformers para Protobuf >=4 é o mesmo
  blob nos dois commits e não declara uma versão do runtime.
  A ausência dessa declaração **não** aprova a compatibilidade.
- DecodeError tem a mesma declaração em ambas as fontes Protobuf.
  No entanto, o tratamento de ausência de Protobuf no helper de
  exceções de Transformers muda: a referência lança ImportError,
  a alternativa devolve um tuple vazio. O extrator SentencePiece
  também muda de SentencePieceProcessor para a via de schema
  Protobuf. Estas diferenças devem constar dos casos negativos.
- Qwen3.5/BPE tem tokenizer.json no manifesto oficial do modelo.
  Ainda não foi provado que o caminho feliz BPE alcança o módulo
  gerado, nem que os imports transitivos são seguros. O problema
  demonstrado é condicional à via de SentencePiece; não uma
  declaração de que toda a conversão de texto falha.

## Comparação e regressões

Referência simplificada sintética: presença de pacote e DecodeError,
não comportamento de produção. Candidato: preflight que distingue
ausência de validator, runtime anterior, domínio errado, bypass e
dados inválidos. Combinadas sete versões hipotéticas, disponibilidade
de dependências/validator, dois domínios e bypass: 224 casos, quatro
passagens esperadas apenas do gate de versão. Referência 172/224,
52 falsos aceites; candidato 224/224, zero falsos aceites.
Igual resultado no Windows e executor independente. Uma passagem do
gate **nunca** autoriza instalação/conversão. As versões hipotéticas
não foram instaladas nem qualificadas como runtimes reais.

- Windows: 11/11 regressões novas, 0,017 s; matriz 0,0011415 s.
- Executor independente: 11/11 novas (0,011 s), 81/84 anteriores
  (três skips nativos Windows), 11/11 pré-flight tokenizer e 10/10
  Torch. Matriz e AST executados separadamente. Não é benchmark
  de inferência, qualidade de pesos ou latência Morpheus.

Reprodução: obter as fontes públicas nos refs do manifesto PINS,
nomeá-las conforme as chaves com extensão .py, verificar as
identidades de blob; executar
`python -B converter_protobuf_contract.py --sources source-witness`
e `python -B -m unittest -v test_converter_protobuf_contract.py`.
Não importar nem executar essas fontes; só análise AST.

## Próxima hipótese

Qualificar origem/licenças das dez pendências transitivas da
alternativa, sem executar nem instalar artefactos ainda. Após
clearance, ensaio isolado e sem rede dos imports e do tokenizer
BPE com inputs sintéticos e negativos, incluindo a via gerada
SentencePiece, comparando identidades/roundtrip/IDs. Verificar bytes
dos wheels: o tag de fonte não prova o conteúdo do wheel.
Não repetir os ensaios tokenizer/Torch/Protobuf já auditados. Sem
mudanças de gates, modelos, cadências, produção, versão ou promoção.
