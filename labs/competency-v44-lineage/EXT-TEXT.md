# EXT.W — classificação de respostas textuais

O avaliador anterior recebe inteiros. A fronteira entre texto e inteiros importa porque extrair os números de uma resposta pode apagar dúvidas, sinais ou texto adicional. Esta experiência define a gramática antes de observar respostas. Aplica-se a um protocolo sintético de avaliação e não altera as regras de treino ou de produção.

## Contrato

Verificar previamente a origem, o pedido, a modalidade, a conclusão, o emparelhamento e a referência independente. A modalidade direta pede uma palavra decimal sem sinal. A modalidade por passos pede quatro inteiros, pela ordem byte, bit de sinal, valor com sinal e palavra. Usa-se um único espaço ASCII entre campos. A representação decimal admite zero ou até dez algarismos ASCII, sem zeros iniciais, com sinal menos apenas para valores negativos. Outros valores numéricos canónicos continuam visíveis como erros. Não remover espaços, explicações ou fragmentos antes da classificação.

Para D0 com byte baixo 128, o resultado direto é `65408` e a sequência correta é `128 1 -128 65408`. A sequência `128 0 128 65408` acerta na palavra e diverge no segundo campo. A resposta `65408?` viola o formato. Uma resposta apenas com a palavra não mostra os passos. Ver [Motorola M68000PRM, EXT, página 4-106](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=210). Avalia-se apenas a palavra inferior.

A função devolve exatidão da palavra e primeira divergência observada. Uma palavra exata com passos incorretos não valida o raciocínio. Preservar todos os casos no denominador e contar os erros de formato separadamente. Uma referência inconsistente invalida o ensaio mesmo perante texto malformado.

## Ensaio reproduzível

Executar com Python 3 nesta pasta.

```sh
python -B bench_ext_text.py
python -B -m unittest -q test_lineage_panel test_ext_refresh test_ext_steps test_ext_text
python -B -O -m unittest -q test_lineage_panel test_ext_refresh test_ext_steps test_ext_text
```

O comparador permissivo foi criado para o ensaio. Ambos os percursos usam a mesma função de classificação numérica e os mesmos textos. A referência usa conversão assinada de bytes independente da decomposição. Os oito formatos inválidos escolhidos por resposta mantêm números que um extrator permissivo recupera. Esta é uma bateria adversarial e a taxa de erros não estima a frequência destes casos em respostas reais.

| Métrica sintética nos 256 bytes | Extração permissiva | Contrato explícito |
|---|---:|---:|
| Respostas corretas reconhecidas | 512/512 | 512/512 |
| Formatos inválidos aceites | 4096/4096 | 0/4096 |
| Mutações numéricas rejeitadas por formato | 0/1280 | 0/1280 |
| Divergências com palavra certa identificadas | 768/768 | 768/768 |

Os testes cobrem todo o domínio para qualificar o avaliador. Não constituem um conjunto independente para avaliar um modelo. Antes de medir geração direta e por passos, voltar a excluir operandos de todos os lotes, painéis e controlos aplicáveis. Manter apenas pares completos disjuntos, congelar o conjunto e comparar os dois percursos com a mesma revisão e limites. Não deduzir ganho de pesos ou latência destes testes.
