# Reconstrução de várias horas com uma única leitura (experimental)

Base: PR #51, commit `6429334495774a7dde1f34ac11fea1203787d537`. A seleção pelo instante UTC corrigiu omissões por mtime, mas reconstruir H horas através de H scans completos repete as mesmas leituras, validações e parsing. Hipótese: uma passagem delimitada pela árvore permite calcular as H projeções com as mesmas regras e sem repetir I/O.

## Implementação

`hourly_batch_membership.scan_hours(runs, starts)` recebe 1–24 inícios de hora UTC distintos e devolve um mapa ordenado por hora. Aceita lacunas. Normaliza offsets zero para UTC antes da aritmética. Para instantes numéricos usa a contagem epoch original e procura a última fronteira inicial não superior ao valor (`bisect_right`); o fim é exclusivo, incluindo o caso imediatamente anterior à fronteira que arredonda para o microssegundo seguinte. Para timestamps textuais usa a hora UTC derivada. Não usa mtime para seleção.

Preserva os auxiliares e guardas estritos do PR #51: bytes do mesmo payload, validação JSON, limites de entradas e bytes globais da passagem, classificação de diretórios incompletos, hashes, links e mutação observada. Dados inválidos em qualquer hora pedida impedem o retorno de todos os resultados; JSON/timestamp inválido em qualquer relatório invalida a passagem. Não publica, não altera dados, não adota registos históricos. O chamador deve terminar a seleção antes de qualquer publicação e usar o plano imutável do PR #50, sem prometer uma transação entre horas. Os campos scanned_reports/bytes/entries/unfinished são metadados da *mesma passagem*, não se somam entre horas. Os contadores de aprendizagem continuam por hora e não são exemplos únicos deduplicados.

A versão inicialmente refatorada alterava o caminho de uma única hora e mostrou P95 variável, incluindo uma regressão de 147,198 → 166,094 ms. Por isso foi descartada: o módulo original `hourly_membership.py` fica integralmente byte-idêntico ao PR #51 e a candidatura de uma hora delega à função original. O módulo separado experimental reutiliza os auxiliares de validação; uma futura integração deve preservar testes de equivalência para evitar divergência das duas travessias.

Documentação técnica: [Python bisect](https://docs.python.org/3/library/bisect.html), [os.scandir](https://docs.python.org/3/library/os.html#os.scandir). Uma travessia não constitui um snapshot; a árvore tem de estar quiescente e autorizada pelo lease existente. As verificações de identidade detetam alterações observáveis, não protegem de escritores hostis nem certificam a completude histórica.

## Evidências medidas

Linux x86_64 independente, Python 3.12.16; CPU e filesystem sintéticos, sem nó GRID/GPU/modelos. Fixture de 1024 relatórios, 5 diretórios inacabados e um ficheiro não relacionado; mtime deslocado ±3 dias; 64 membros por hora, os restantes fora do intervalo. Identidade de todas as projeções, hashes, contadores, ordenação e metadados comparada à referência original exata do PR #51 (SHA-256 `111b60201d3165f2c56f2e9328ccf26ee339135b66b54eae60619f0f63e9dd4b`) em 21 rondas alternadas. Manifesto esperado `76aa3274f6400fe55d129e3be15e242a5d4e73fe350c79c4ae500c7b44a61ec9`; fixture idêntica em todas as medições, incluindo referência anterior à edição. Tempo para seleção+agregação (cache quente), sem publicação, P95 nearest rank.

| Cenário | Referência | Candidato |
|---|---:|---:|
| Uma hora: P50 / P95 (ms) | 135,784 / 262,860 | 134,381 / 223,013 |
| Uma hora: membros corretos | 64/64 | 64/64 |
| Seis horas: P50 / P95 (ms) | 676,932 / 1078,636 | 119,229 / 247,587 |
| Seis horas: membros corretos | 384/384 | 384/384 |
| Seis horas: relatórios lidos | 6144 | 1024 |
| Seis horas: bytes de payload lidos | 2 953 242 | 492 207 |

Seis horas: P50 -82,4% (5,68×), P95 -77,0%, leituras de payload -83,3%; nenhum membro omitido, inesperado ou com hash errado. O controlo de uma hora usa o mesmo percurso original e não constitui ganho de velocidade demonstrado; a variabilidade da máquina independente afeta os números. A redução de leituras é determinística neste conjunto. Não medir estes bytes como tráfego físico de disco. Resultados, baseline e variantes descartadas em `hourly-batch-result.json`.

65/65 testes finais: 17 novos, 48 regressões anteriores intactas (PR #51/#50/#46). Verificadas fronteiras numéricas, offsets, lacunas, hora vazia, limite global com contagem testemunhada de leituras, inputs inválidos, retorno sem resultados parciais, mutação, links, integridade e delegação do caminho único. As fixtures são exclusivamente sintéticas, reservadas a avaliação; não pertencem a treino.

## Reproduzir

A partir de result_publication, com o histórico Git autorizado, extrair apenas a referência de código fixada:

```sh
git show 6429334495774a7dde1f34ac11fea1203787d537:labs/competency-v45-transfer/result_publication/hourly_membership.py > /tmp/neo-hourly-reference.py
python -m unittest -v test_hourly_batch test_hourly_membership test_hourly_bundle test_publication
python bench_hourly_batch.py --reference /tmp/neo-hourly-reference.py --rounds 21
```

O benchmark verifica hash exato antes de carregar a referência. Não necessita de rede nem de relatórios reais.

## Limites e próximo gate

Não instalado, não aplicado ao driver, não testado em NTFS nem numa árvore real; não mede latência Morpheus, estado de treino, score/ganho de pesos ou retoma real após reinício. Validar em staging NTFS com lease, recursos e esquema real autorizado, medir seleção + publicação imutável e conflitos/incompletude. Construir exclusivamente horas ausentes, publicar separadamente em ordem, assinalar lacunas e hora real de reconstrução, nunca sobrescrever. Se houver erro, não inventar zeros nem considerar fila/recursos atuais como evidência histórica. Sem alteração de cadência, gates, versão, promoção ou merge.
