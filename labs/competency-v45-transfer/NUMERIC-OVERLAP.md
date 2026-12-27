# NEO — rastreio conservador de sobreposição ADD.W
Experiência isolada, sem alteração de gates ou do scorer. Uma igualdade de prompt normalizado não é suficiente para excluir exemplos equivalentes: o resultado carry de ADD.W depende dos 16 bits baixos e é comutativo. Uma permutação, outro formato numérico ou a mudança dos bits altos pode esconder o mesmo par de operandos.

O rastreio procura pares não ordenados módulo 65536 em ocorrências distintas de uma mesma linha, incluindo representações decimal, hexadecimal, binária, signed e normalização NFKC. Literais ambíguos são tratados conservadoramente. Não combina alternativas do mesmo token nem números de linhas diferentes. Rejeita limites excedidos e campos não suportados em vez de declarar ausência de sobreposição.

## Comparação reproduzível (dados sintéticos)
- 120 candidatos, 120 linhas, 80 sobreposições conhecidas.
- Igualdade de prompt: 60/120 decisões corretas, 20/80 sobreposições detetadas, 60 falsos aceites, 0 falsas rejeições.
- Rastreio combinado: 120/120 decisões corretas, 80/80 sobreposições detetadas, 0 falsos aceites/rejeições neste conjunto controlado.
- 120 repetições alternadas por braço: P50 0,079860 → 1,013444 ms; P95 0,196986 → 1,827179 ms. O benefício é deteção, não velocidade.
- 96 regressões aprovadas (85 anteriores + 11 novas); referência C11 independente: 1348 casos, zero divergências. Não é execução M68K ou ARM64 nativa.

Executar no diretório deste laboratório: `python -m unittest discover -v` e `python bench_numeric_overlap.py`. A referência requer compilador C disponível. O baseline foi definido para esta experiência, não representa um gate de produção.

## Limites e próximos passos
Números de identificadores, respostas e exemplos alheios à operação podem rejeitar pares genuinamente novos. Expressões calculadas, codificações e paráfrases arbitrárias, fontes não materializadas e pré-treino não estão cobertos. Ausência de colisão não é clearance. O custo cresce com o volume de linhas; a leitura privada limitada por tempo não pode ser considerada uma auditoria integral. Não publicar os casos de avaliação reais; reconstruir a proveniência e as versões geradoras, continuar por lotes retomáveis e verificar disjunção antes de congelar casos novos. Só depois comparar as terminações no mesmo modelo e percurso. Sem treino, inferência de modelo, promoção ou alteração de produção.
