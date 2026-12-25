# Inspeção estrutural offline de wheels (experimental)

Hipótese: fixar tamanho e SHA-256 do arquivo e SHA-256 do METADATA não demonstra
que o wheel internamente cumpre as invariantes necessárias à instalação.
Mesmo um arquivo malformado pode ser fixado de forma consistente. A ferramenta
compara uma referência mínima com uma inspeção conservadora, sem instalar,
extrair, executar ou importar ficheiros do wheel. A referência é experimental;
não representa uma vulnerabilidade demonstrada no instalador ou em produção.

## Reproduzir

Em Python 3.12, dentro deste diretório, sem rede e sem dependências externas:

    python -B -m unittest -v test_wheel_inspect
    python -B test_wheel_inspect.py

Matriz de 52 casos sintéticos originais, cada um com identidade e hashes
fixados (exceto nos testes deliberados de divergência): 5 válidos e 47 inválidos.
Inclui casos negativos de caminhos Windows, colisões, metadados, tags,
inventário RECORD, algoritmos de hash, licenças declaradas, compressão e limites.
As verificações adicionais exercitam adulteração do ZIP, consumo de recursos
e cancelamento. Não se trata de um conjunto de treino ou de avaliação de modelos.

| Ambiente | Válidos aceites (ambos) | Inválidos rejeitados, referência | Inválidos rejeitados, candidato | Tempo referência/candidato |
|---|---:|---:|---:|---:|
| x86-64, Linux, isolado | 5/5 | 2/47 | 47/47 | 11,83 / 53,10 ms |
| Windows x86-64, perfil experimental, lease confirmado | 5/5 | 2/47 | 47/47 | 8,88 / 31,15 ms |

Sete grupos unittest aprovados em ambos. Regressão independente Linux dos
módulos de preflight anteriores: 81/84 executados e aprovados, 3 skips
específicos Windows. Os tempos são observações de uma execução da matriz,
não P50/P95, nem latência de inferência. O custo de inspeção é superior ao
da referência simples, como esperado pela leitura integral dos conteúdos.

## Limites e próximos passos

A política do protótipo aceita um subconjunto restrito e não pretende
implementar todos os wheels válidos: caminhos ASCII conservadores,
sem ZIP64 ou assinaturas RECORD legadas, compressão STORED/DEFLATED,
orçamentos explícitos e inventário completo. A presença de caminho de licença
não demonstra licença adequada, e a listagem de nomes nativos não verifica
o conteúdo executável ou a proveniência do build. A verificação de estrutura
não é uma autorização de download, instalação, importação ou execução.
Nenhuma aquisição de wheels ou execução de modelo foi feita neste ciclo.
Manter os gates existentes; apenas após autorização apropriada, inspecionar
os artefactos reais fixados, rever proveniência e licenças, qualificar runtime
e medir o candidato em holdout independente.

Referências normativas:
- https://packaging.python.org/en/latest/specifications/binary-distribution-format/
- https://packaging.python.org/en/latest/specifications/recording-installed-packages/
