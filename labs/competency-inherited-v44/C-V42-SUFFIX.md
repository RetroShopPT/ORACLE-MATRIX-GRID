# NEO — diagnóstico parcial de linhagem C v42

A aquisição de um adaptador experimental não equivale a aprendizagem independente.
O verificador anterior, destinado a M68K, rejeita corretamente um relatório C.
A ferramenta adicional preserva essa rejeição para admissão, mas permite auditar
o sufixo documentado de uma cadeia C v42: identidades SHA-256, artefactos, domínio,
revisão, currículo, banco e os três splits de cada lote. Se a cadeia chega a um
antepassado sem metadados, continua `legacy_unknown`: não reconstrói ligações
por data nem declara o conjunto de exclusão completo.

O diagnóstico compara os dados efetivamente registados como treino (80 linhas
por lote) com a validação e teste do candidato. A comparação textual abrange os
registos conhecidos. A projeção semântica **só** cobre a expressão C
`(x ^ (x >> n)) & 255u` para uint32 e shifts 1–12: descartar bits que não podem
contribuir para o byte baixo. Não é uma prova geral de não contaminação. Não
admite avaliação, não carrega modelos, não cria treino nem modifica dados.

## Testes isolados (Python 3.12.16; C11)

- 11/11 grupos de testes, incluindo 15 mutações de metadados e invariantes.
- Fixture sintética pública de três lotes: método original rejeita C sem
  diagnóstico de sobreposição; diagnóstico proposto verifica 300 linhas
  conhecidas (240 de treino), deteta uma colisão exata com treino ancestral
  e uma colisão projetada não textual. Continua a rejeitar admissão.
- Referência C compilada: 4 800 avaliações, 2 400 pares de operandos
  equivalentes, zero divergências da operação e sua projeção.
- 40 pares de execução na mesma fixture: P50/P95 de 0,094/0,145 ms na
  rejeição anterior e 2,689/3,567 ms no diagnóstico. São percursos com
  trabalho diferente, não um ganho de latência de inferência.
- Validação nativa do candidato real não concluída: sem lease autorizado.
  Não se declara uma contagem de sobreposição real, nem uma melhoria de pesos.
  O software fica em staging; não altera gates, serviços, dados ou versões.

Para reproduzir sem dados privados, na pasta deste módulo:

```sh
python -B -m unittest -v test_audit_v42_c_suffix
python -B check_native_reference.py --cc cc
```

O CLI local aceita apenas caminhos explícitos para registos e banco já
existentes, identificação do candidato e pin do relatório/revisão; imprime
apenas agregados. A qualificação completa depende de uma raiz verificável e
avaliação independente separada, não deste diagnóstico.
