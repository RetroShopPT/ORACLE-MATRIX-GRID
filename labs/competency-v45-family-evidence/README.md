# Diagnóstico experimental por competência V45

Uma pontuação agregada de tradução e execução não identifica quais das duas
competências melhoraram. Por exemplo, com 7 seleções e 3 execuções, um total
sintético de 4→6/10 sem regressões é compatível com 0, 1 ou 2 novas execuções
corretas. Não se pode atribuir as correções a uma família pelo total.

`paired_families` recebe os vetores booleanos **já calculados**, alinhados com
as mesmas linhas de uma avaliação congelada. Preserva as contagens agregadas
sem mudar critérios de aceitação. Acrescenta, por família, total, acertos
semânticos e exatos antes/depois, correções e regressões. Rejeita contagens
incompatíveis, tipos errados, famílias desconhecidas e IDs duplicados. Não
retém IDs, respostas, prompts ou textos. O chamador deve garantir identidade
e alinhamento dos vetores com a mesma lista: o código não autentica os inputs.

Para relatórios históricos sem flags individuais, `aggregate_bounds` calcula
intervalos marginais exatos das atribuições possíveis, não uma estimativa nem
uma observação retroativa. Com B acertos antes, C depois e R regressões, há
C−B+R correções, B−R acertos estáveis e N−C−R erros estáveis. Cada família
pode conter qualquer subconjunto do tamanho indicado desses quatro grupos;
o mínimo/máximo de ganho é obtido escolhendo primeiro regressões/correções,
respetivamente. Os extremos marginais não são necessariamente simultâneos.

## Reproduzir

```sh
python -B -m unittest -v
python -B benchmark.py
```

A referência agrega os mesmos pares de flags sem informação da família.
A comparação sintética enumera 3 150 atribuições com 4 acertos iniciais e 2
correções em dez linhas (7+3). Produz um único relatório agregado, que não
identifica a contribuição de execução, versus 3 150/3 150 atribuições
corretas no candidato; todas as contagens anteriores são preservadas.
O teste exaustivo adicional cobre 36 408 atribuições de transições, tamanhos e
partições (linhas 1–6), comparando os limites com enumeração independente.
Os tempos do benchmark são exclusivamente de processamento de flags na CPU,
não inferência, TTFT ou latência end-to-end. Registar o ambiente e as medições
a cada execução.

## Limites e próximos passos

Não carrega modelos, não faz treino, não edita filas, não estabelece
independência de datasets/linhagem e não demonstra ganho de pesos. Não
reconstitui estados históricos desconhecidos. Uma integração futura deverá
ser avaliada em staging e revista explicitamente; não altera nenhum gate,
routing ou processo em produção. Para aprender aritmética exata, avaliar
seleção e execução separadamente num holdout novo, congelado, semanticamente
disjunto e com linhagem verificada. Não contar resultados de ferramentas
determinísticas como ganhos dos pesos.

Execução isolada Linux x86_64/Python 3.12.16: 5/5 grupos de testes aprovados,
3 150/3 150 contagens preservadas e corretas. Numa passagem intercalada,
P50/P95 de 1,629/2,427 µs (agregado) e 14,627/26,738 µs (por família).
É um custo adicional de diagnóstico, não uma otimização de latência.
