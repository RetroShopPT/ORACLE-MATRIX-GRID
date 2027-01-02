# Exposição por operação em ARM64

Uma pergunta diferente pode representar os mesmos operandos. Esta auditoria offline verifica apenas a cadeia de adaptadores experimentais ARM64 no âmbito `v42_project_traces`. Requer o caminho de execuções, o banco JSONL e as referências independentes do banco, do relatório candidato e da revisão do modelo.

```python
from v42_exposure import audit
summary = audit(runs, bank, bank_sha256, candidate_name, report_sha256, revision)
```

O verificador segue os pais explícitos até à raiz. Confere os dois artefactos de cada adaptador, o lote ordenado e os identificadores de treino, validação e teste. Um elo desconhecido, outra revisão, um lote alterado ou uma etiqueta divergente interrompe a avaliação. O código lê os dados uma vez por ficheiro e não importa o gerador nem carrega pesos. O banco e o relatório de partida devem provir de uma fonte de confiança.

Comparam-se as perguntas literais e uma chave conservadora por operação sobre os mesmos conjuntos. A contagem representa itens do destino com pelo menos uma correspondência. A chave conserva a família e os parâmetros relevantes. Em UBFIZ de largura 8 usa o byte baixo e a posição. Para a mesma posição, 1 e 257 têm o mesmo byte baixo. O valor 2 na posição 1 e o valor 1 na posição 2 produzem o mesmo resultado mas requerem operações diferentes. Num anel, a chave conserva a capacidade e ambos os índices reduzidos módulo capacidade. Uma translação simultânea dos índices pode preservar o espaço livre sem repetir os operandos. Na extração de campo, conservam-se também os bits abaixo do campo, o que pode subestimar equivalências.

## Reprodução

Na pasta deste documento, executar `python -B -m unittest discover` e `python -B bench_v42_exposure.py`. O ensaio sintético usa 6 272 pares ordenados, incluindo comparações simétricas, com 3 136 equivalências e 3 136 controlos negativos em UBFIZ e anéis. O critério literal detetou 0 equivalências. A chave detetou 3 136, com zero falsos positivos em ambos os métodos. São casos construídos para testar invariâncias, sem estimativa da frequência em dados reais.

O resultado não prova independência de um conjunto de avaliação, ausência de exposição no modelo de base ou ganhos de aprendizagem. O âmbito v45 requer uma verificação própria. Não há admissão de dados nem alteração da política ativa.

Referência técnica para UBFIZ em registos W [Arm Instruction Set Reference Guide](https://support.arm.com/documentation/100076/0100/A64-Instruction-Set-Reference/A64-General-Instructions/UBFIZ).
