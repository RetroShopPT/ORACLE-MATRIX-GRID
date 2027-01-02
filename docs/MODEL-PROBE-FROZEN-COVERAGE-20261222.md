# Cobertura do holdout congelado — 2026-12-22

## Regressão reproduzida

A referência do comparador (commit `cf017d5b7701cc70b9ab0e9446e61eced0cc4b3e`)
verificava igualdade entre os dois relatórios e contrato de execução, mas não
a correspondência entre os casos e o holdout pré-aprovado. Dois relatórios
igualmente truncados podiam receber `comparison_verified: true`, enviesando
o denominador. Uma igualdade de hashes declarados não prova a sua origem.

## Alteração isolada

A comparação estrita exige agora o SHA256 do conjunto fixado por uma
auditoria independente, não extraído de um dos relatórios. Regenera
localmente o conjunto a partir do seed registado, verifica ambos os digests,
a unicidade dos IDs e a cobertura integral de casos/domínios. Uma resposta
incompleta continua no denominador; um caso ausente invalida a comparação.
A ordem das linhas não altera a cobertura. Os metadados de identidade e
regressões do ciclo anterior continuam obrigatórios, e a latência de
múltiplas sessões continua indisponível.

A CLI requer explicitamente `--expected-suite-sha256` para a comparação
estrita. `--legacy-unverified` mantém análise histórica sem qualificação
para ranking; o método independente `validate_coverage` pode auditar
cobertura histórica sem reclassificar precisão ou latência.

## Evidência comparável

Oito pares deliberadamente inválidos, com ambos os relatórios adulterados
da mesma maneira: truncado, um caso, ID substituído, domínio trocado, caso
extra, hash incorreto, seed incorreto e outro conjunto válido mas não
autorizado. Antes 8/8 foram aceites; depois 0/8. O controlo válido, a cobertura
permutada e uma execução de 24 casos com 23 respostas completas passaram.
A ausência de pin independente falha na variante estrita.

| Ambiente | Falsos pares aceites (antes/depois) | Suite unitária |
|---|---:|---:|
| Windows | 8/0 | 31/31 |
| Linux | 8/0 | 31/31 |
| Ensaio suplementar | 8/0 | 31/31 |

Os 15 grupos de assertivas do probe e oito do comparador histórico também
passaram nas três execuções. Testes diretos, com os locks existentes nos
nós locais; não são jobs expedidos pelo GRID nem novos exercícios de treino.
O Mac não executou o ensaio.

No Linux, auditoria **só leitura** de dois relatórios reais já existentes
confirmou cobertura de 24/24 para ambos (8 M68K, 8 ARM64, 4 programação,
4 aritmética em PT). As 24 e 22 respostas completas anteriormente
registadas continuam distintas da cobertura. Não foram efetuadas novas
inferências. Ambos os relatórios históricos continuam não qualificados
pelo contrato estrito atual; não se inventaram metadados para os promover.

## Limites e reprodução

```sh
python -m unittest -q
python model_probe.py --selftest
python compare_reports.py --selftest
# Comparação real somente com pin de fonte independente:
python compare_reports.py BASE.json CANDIDATE.json --expected-suite-sha256 SHA256_DO_HOLDOUT
```

O método verifica integridade estrutural e correspondência ao corpus
determinístico local, não a verdade das respostas, a procedência da
pré-formação, nem a identidade efetiva do motor/hardware. A garantia
depende da proveniência independente do pin, gerador e verificação de
identidade pelo chamador. A mudança deliberada de interface é experimental;
nenhum consumidor ativo, modelo, gate de produção ou tarefa foi alterado.

A comparação Llama/Qwen permanece pendente de uma janela com lease,
prioridade interativa e estado/margem elegíveis. Sem promoção, merge,
treino nesta hipótese ou ganho de precisão/latência de Morpheus
demonstrado. Não publicar relatórios locais, seeds privados ou respostas.
