# NEO — extensão experimental do diagnóstico de linhagem Python v42

A referência C da PR #33 (commit
`e94d9b472d769fde3299027c6cf3bdd00e471c3e`) recusa corretamente um candidato
Python. A proposta mantém o ponto de entrada C e a sua saída inalterados,
partilha as verificações de identidade de lote e cadeia e adiciona um ponto
de entrada **exclusivo** para Python. Não altera a regra de admissão nem
constitui uma avaliação de pesos.

## Limites de evidência

- Verifica o pin do relatório, revisão, modelo, currículo, banco, identidade
  dos três splits, artefactos e ligações explícitas aos antepassados.
  Não reconstrói ascendência por data ou nome.
- Compara texto exato de treino conhecido com validação/teste atuais.
  Não considera validações/testes ancestrais como treino.
- Uma única projeção de operandos: pergunta pública v42 de ring buffer
  circular com uma posição reservada, prefixo literal PYTHON e capacidade
  2 a 2^32-1, índices u32. A gramática deriva da família 9 de
  `labs/v42-independent/projection42.py`; não se presume a sua frequência
  no banco real.
- Chave (capacidade, leitura % capacidade, escrita % capacidade), não a
  resposta. Exemplo: capacidade 7, leitura 2, escrita 4, são equivalentes
  a leitura 16, escrita 25. Em ambos os casos há 4 posições livres.
  Uma resposta igual para resíduos diferentes não implica exposição dos
  mesmos operandos.
- Outros formatos não têm projeção qualificada; a contagem fica explícita.
  Mesmo com zero colisões conhecidas, a independência semântica é **falsa
  como afirmação de validação** (`semantic_independence_verified=false`).
  Uma raíz sem âncora independente continua não admitida.
- Nenhum modelo carregado, nenhum treino, promoção, alteração de gates ou
  escrita de estado real. Sem lease, não foi auditada a cadeia de um
  candidato real; os resultados abaixo são exclusivamente sintéticos.

## Reprodução e resultados

Python 3.12.16, Linux x86_64, ambiente isolado:

    cd labs/competency-inherited-v44
    python -B -m unittest -q test_audit_v42_c_suffix test_audit_v42_python_suffix
    python -B bench_python_suffix.py --baseline /path/to/pinned/audit_v42_c_suffix.py

- 11/11 grupos de regressão C, mais 7/7 Python (18/18).
- Fixture de três lotes, 300 linhas, 240 de treino; duas ligações parentais
  comprovadas e raiz legacy_unknown. A referência recusa Python, a candidata
  diagnostica um hit textual no teste e um hit projetado não textual na
  validação, ambos com treino ancestral; 8/10 validação e 10/10 teste sem
  projeção reconhecida. Nenhum resultado é admitido. Um controlo adicional com raiz fresh explícita
  conserva o estado explicit_fresh_unanchored e também recusa admissão.
- 11 439 estados de rings, capacidades 2..32, verificados por travessia
  independente de posições (não a fórmula de subtração modular). Confirmada
  equivalência quando os índices são acrescidos de múltiplos da capacidade;
  índices diferentes com igual resultado não são colapsados.
- 40 pares de medições alternadas: referência (recusa) P50/P95
  0,864/2,987 ms; candidata (diagnóstico) 3,701/5,555 ms. Trabalho diferente:
  custo de cobertura adicional, não ganho de latência de inferência.
  Resultado C completo idêntico em ambos os commits na fixture.
- Tampering de artefacto e domínio misto recusados; extremos e formatos
  inválidos não projetados.

Próximo passo: adquirir o lease autorizado, verificar os pins do candidato
real e executar o diagnóstico só de leitura. Só depois de linhagem e
separação de treino/validação/teste qualificadas se poderá preparar uma
avaliação independente. A bateria aqui fica reservada à regressão.

Referência de semântica do módulo: documentação Python 3.12,
https://docs.python.org/3.12/reference/expressions.html#binary-arithmetic-operations .
