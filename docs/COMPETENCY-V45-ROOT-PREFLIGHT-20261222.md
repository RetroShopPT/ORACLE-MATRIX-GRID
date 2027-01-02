# V45: preflight experimental de proveniência da raiz (22/12/2026)

## Hipótese única

A verificação de integridade genérica do adaptador não basta para admitir uma avaliação V45 por competência. É necessário vincular a impressão digital do relatório escolhido, identidade (modelo, revisão, currículo, banco, tarefa), estado experimental não promovido, artefactos, ausência de replay, shards e fingerprints dos splits, até uma raiz fresca explícita. A proveniência continua distinta da independência dos dados. Não reconstruir pais por ordem cronológica.

O preflight é isolado e de leitura: não substitui nem modifica o verificador ou gates ativos, não carrega modelos, não treina, não promove. O hash fornecido pelo chamador deve provir de um registo confiável anterior; capturar o hash atual é inventário, não autenticação independente. Os hashes distintos de splits não provam ausência de interseção. A auditoria semântica e a verificação de batches ainda são necessárias.

## Comparação reproduzível

No diretório `labs/competency-v45-root`:

```sh
python -m unittest -v test_root_preflight
python benchmark_preflight.py adapter_lineage.py
```

O snapshot genérico de referência tem SHA-256 `3f858be3b9ce71ecfdd04f2b20a7d27b28716d568a8f7e34a21c53864899787d`. Mesmos bytes em Windows e Linux. Fixtures sintéticas sem dados de treino ou avaliação. Em 17 cenários (2 positivos, 15 negativos), a referência genérica corresponde a 8/17 dos critérios *mais estritos*; o preflight a 17/17. Os 9 casos aceites pela referência mas rejeitados pelos critérios V45 são modelo/tarefa distintos, promoção, adaptador não guardado, replay, shard repetido, fingerprints de splits coincidentes, âmbito de treino incompatível e hash de cabeça incorreto. Não é uma alegação de erro do verificador genérico no seu próprio contrato.

| Nó | Baseline | Preflight | Mediana por chamada (ms) |
| --- | --- | --- | --- |
| Windows | 8/17 | 17/17 | 6,553 → 8,065 |
| Linux | 8/17 | 17/17 | 0,316 → 0,442 |

4/4 grupos unittest em cada nó (mesmos testes, não 8 grupos únicos); 85 chamadas por método e nó, 5 repetições por cenário. O preflight acrescenta custo nesta micro-medição de ficheiros sintéticos, por isso não é otimização de latência nem medição do Morpheus. A pesquisa direta Linux não foi um job GRID.

## Resultado real

Inventário local de 1 071 relatórios de treino contínuo: sete candidatos V45 ARM64 aceites experimentalmente, **zero** com raiz explícita verificável tanto pelo verificador de referência como pelo novo preflight. Seis chegam a ascendência legada sem pai identificado, um registo indica raiz fresca mas não tem linhagem explícita nem referência inversa explícita nos relatórios consultados. Não inventar ligações nem retreinar o candidato já bloqueado. A busca limitada não demonstra inexistência de cópias noutros locais. Preservada a fila de remediação. Sem modelo avaliado, dados admitidos, treino, promoção, alteração de runtime Faithful ou ganho de pesos.

Próximo passo: preparar candidato de raiz fresca realmente vinculado ao manifesto (sem answer-only), holdout independente por família, autorização de lease e recursos; medir baseline/candidato no mesmo percurso. Alternar com Faithful (trace+IRQ/mascaramento IPL7 mantido) em hipótese separada.
