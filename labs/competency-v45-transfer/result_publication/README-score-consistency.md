# Qualificação experimental de contagens emparelhadas antes do agregado horário

**Hipótese única:** o scanner experimental pode aceitar contagens
impossíveis de um relatório NEO, e um relatório válido pode compensar
essa inconsistência no agregado. Isto prejudica a auditoria de ganhos
e regressões. Base: PR #53, commit
`c6f0ddb5ddb3e2fde678650ec45eb2d3e12a2a8e`. O contrato de score
binário emparelhado está expresso em
`labs/competency-v45-transfer/frozen_transfer.py:69`, blob Git
`9e935284d4c47303a0cf570547a87ed6c12e7dc8`: regressão significa
baseline correto e candidato incorreto. A correspondência deste
contrato com todos os relatórios históricos do coordenador real **não
foi confirmada**; não ativar a alteração fora do laboratório.

## Correção e contraexemplos

Sejam N o total, B o número de acertos baseline, C o número de acertos
candidato e R as regressões. As quatro populações possíveis são:

- ambos corretos: B−R;
- só baseline correto: R;
- só candidato correto: C−B+R;
- ambos incorretos: N−C−R.

Todas devem ser inteiros não negativos. Assim, quando os campos
relevantes estão disponíveis, cada contagem não excede N e
max(0,B−C) ≤ R ≤ min(B,N−C). Campo ausente/nulo continua desconhecido:
validam-se apenas as relações determinadas pelos campos presentes.
Exemplo: N=4, B=3, C=1, R=1 é impossível; exige pelo menos duas
regressões. N=20, B=8, C=8, R=4 é válido, e a soma dos dois (24,11,9,5)
parece válida. A validação tem de ser por relatório, não pelo total
horário.

A referência aceita ambos. O candidato rejeita a contagem impossível
com `invalid_report` sanitizado, sem devolver agregado parcial. Usa
a mesma função de validação em hora única e pesquisa multi-hora já
existente. Não escreve os relatórios, não modifica rótulos, não altera
os gates de treino, nem decide promoção ou rejeição de modelos.
O caso malformado fora das horas solicitadas mantém o comportamento
parental: é verificado se e quando a sua hora for selecionada.

## Resultados (dados exclusivamente sintéticos)

Linux x86_64/Python 3.12.16 independente, não nó GRID. Enumeração
dos quatro tipos de pares com populações não negativas até total 10,
projetando campos ausentes, contra todos os 7^4 = 2401 tuplos de
campos 0..5 ou desconhecido. Com total desconhecido, há uma realização
com no máximo 10 exemplos se os números observados forem viáveis
(até cinco acertos por braço, ou até cinco regressões). Validação no
percurso real dos dois scanners com 7 contraexemplos, dois splits,
duas modalidades (28 invocações; 7 contraexemplos distintos, não 28
exercícios).

| Métrica | Referência | Candidato |
|---|---:|---:|
| Tuplos logicamente possíveis aceites | 601/601 | 601/601 |
| Tuplos impossíveis aceites | 1800/1800 | 0/1800 |
| Invocações scanner com contagem impossível aceites | 28/28 | 0/28 |
| Hora única, membros exatos em cada ronda | 64/64 | 64/64 |
| Seis horas, membros exatos em cada ronda | 384/384 | 384/384 |
| Hora única P50/P95 (ms) | 155,985 / 287,541 | 162,839 / 258,677 |
| Seis horas P50/P95 (ms) | 124,472 / 176,845 | 144,383 / 450,909 |

Baseline anterior à alteração: 7 rondas, conservado no recibo.
Comparação final: 21 rondas alternadas, mesma árvore sintética de
1024 relatórios, mesmo percurso `scan_hours`, seleção e agregação
incluídas e preparação fora da janela medida. Projeções e agregados
válidos inteiramente iguais em todas as rondas. P95 nearest rank.
Latências variáveis, sobretudo seis horas: **não há ganho de
velocidade demonstrado**; regista-se a sobrecarga observada e exige-se
nova medição NTFS antes de integração.
82/82 testes (74 parentais + 8 novos).

## Limites e próximos passos

Isto testa coerência aritmética necessária, não prova precisão factual,
aprendizagem de pesos, independência da avaliação, identidade de
holdout, ausência de duplicados ou completude dos registos reais.
Os agregados existentes são contagens de apresentações relatadas,
não precisão comparável entre modelos, domínios ou âmbitos
heterogéneos. Valores desconhecidos não são zeros. Não publicar um
ganho de qualidade a partir destes agregados. A hipótese posterior
deve validar identidade/proveniência e granularidade do holdout por
modelo, domínio, hash e âmbito; primeiro confirmar o esquema real.

Sem execução Windows/NTFS/ARM64, inferência, treino, dados de produção,
driver ou coordenador real. A cadeia de publicação write-once fica
inalterada. Rollback experimental: continuar a usar a revisão base,
sem misturar resultados; não requer migração nem reinício. Confirmar
contrato de cada produtor histórico, licença, esquema, leases e
cobertura em staging antes de propor qualquer integração. Não
fundir/promover automaticamente.

Reprodução a partir deste diretório, com as duas fontes exatas da
PR #53 numa pasta de referência externa:

```sh
python -m unittest discover -v
python bench_score_consistency.py --baseline-dir /path/to/pinned-parent --rounds 21
```

O benchmark verifica os blobs Git parentais antes de executar.
