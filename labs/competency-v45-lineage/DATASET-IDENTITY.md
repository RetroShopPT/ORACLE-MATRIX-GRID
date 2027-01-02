# Identidade do conjunto inicial de exercícios

O catálogo identifica os bytes exatos do ficheiro JSONL. O gerador
identifica a lista ordenada de registos, serializada com
`json.dumps(rows, sort_keys=True, ensure_ascii=True, separators=(",", ":"))`
e codificada em ASCII. A ordenação aplica-se às chaves de cada objeto.
A ordem das linhas faz parte da identidade. Esta convenção é específica
do gerador inicial e não deve ser aplicada aos bancos seguintes.

O verificador recebe o conteúdo em memória e dois valores SHA-256
fixados por fontes independentes antes da leitura. Verifica ambos
e rejeita entradas inválidas, chaves repetidas, identificadores ou
perguntas duplicados, respostas numéricas incorretas e quotas erradas.
Um resultado positivo conserva `clearance=False`. Não comprova licença,
ausência de contaminação, correção do texto das perguntas ou aprendizagem.
Não ler registos com conteúdo privado. Não publicar os ficheiros,
resumos criptográficos locais ou exemplos de avaliação.

## Contraexemplos

- Trocar CRLF por LF preserva os registos, mas invalida o resumo do ficheiro.
- Trocar duas linhas preserva as contagens e altera a lista ordenada.
- Trocar a atribuição de um caso de treino e um de validação da mesma
  família preserva as quotas. Mesmo com um novo resumo do ficheiro, o
  resumo anterior dos registos deteta a troca.

## Reprodução

Na pasta deste documento, com Python 3.12 e apenas a biblioteca padrão.

```
python -B -m unittest discover
python -B bench_dataset_identity.py
```

Em Linux isolado, 55 testes anteriores e 8 novos passaram. O ensaio
usa 3 600 casos sintéticos, duas rondas de aquecimento e 20 medições
alternadas. A comparação direta com o resumo da lista rejeitou o
ficheiro válido em todas as repetições. A verificação das duas
representações aceitou-o sempre. P50/P95 de 0,377/0,519 ms para
a comparação direta e 54,499/74,897 ms para a verificação completa.
O custo adicional pertence à auditoria. As repetições usam a mesma
amostra e não são casos independentes. Nenhuma mudança ao treino,
ao catálogo ativo ou ao encaminhamento de pedidos.
