# Dois pedidos com tempos truncados

Um registo de fim ao segundo pode representar qualquer instante dentro desse segundo. Somar durações sobrepostas pode exagerar o tempo ocupado. O varrimento geral em `inventory_time.py` dá limites conservadores. Para dois pedidos, podemos calcular os extremos exatos dentro de um modelo explícito de erro.

## Contrato de medição

Usar apenas dois eventos concluídos e distintos, com o mesmo relógio estável e margens independentes. Cada linha contém o limite inferior do fim e o da duração em milissegundos. Os dois parâmetros de incerteza indicam quanto se pode acrescentar a cada campo. Se os valores forem truncados, usar a largura completa do intervalo como margem superior conservadora, inclusive. Confirmar o formato e as unidades antes da conversão. Quando houver duplicados ambíguos, relógios descontínuos ou eventos em falta, suspender a conclusão sobre o período.

Por exemplo, o [formatador do Gin v1.12.0](https://github.com/gin-gonic/gin/blob/v1.12.0/logger.go) apresenta o fim ao segundo e trunca a duração em unidades diferentes consoante a sua magnitude. Entre um e sessenta segundos usa incrementos de 10 ms. Acima de um minuto usa 10 s. Um valor apresentado de 60 s pode ter origem em ambos os regimes e exige a margem maior. Eventos de regimes diferentes exigem uma margem comum que cubra ambos, ou outra análise. Os resultados só são exatos para os intervalos de entrada declarados.

## Método

Colocar o primeiro fim em zero e o segundo em `g`. A distância relativa tem uma margem de cada lado igual à largura de um intervalo de fim. A duração da interseção é máxima na posição admissível mais próxima de zero e mínima numa das extremidades. Para durações fixas, a união é a soma menos a interseção. A extensão de qualquer pedido para trás só pode aumentar ou manter ambas as medidas. Basta calcular os extremos com ambas as durações mínimas e depois com ambas as máximas.

Dois pedidos distintos de 9 s e 4 s com o mesmo segundo de fim e margens de 1000 ms no fim e 10 ms na duração ocupam em conjunto entre 9 e 10,01 s. Sobrepõem-se entre 3 e 4,01 s. Isto não mede a indisponibilidade, nem prova que um pedido causou a falha de outro. Não se aplica a decisões de recuperação automática.

## Verificação

Executar nesta pasta com Python 3, sem rede.

```sh
python -B bench_inventory_pair.py
python -B -m unittest -q test_quarantine_signal test_watchdog_window test_router_status test_startup_window test_inventory_time test_inventory_pair
python -B -O -m unittest -q test_quarantine_signal test_watchdog_window test_router_status test_startup_window test_inventory_time test_inventory_pair
```

Uma referência independente enumera todos os instantes e durações inteiros admissíveis e conta a união e a interseção de conjuntos de milissegundos. A comparação usa os mesmos 2925 cenários sintéticos com ambas as implementações. A referência anterior recebe os intervalos centrados com resolução duplicada para representar meias unidades. Em 1185 cenários os quatro extremos já eram exatos. Com a especialização para pares foram exatos em 2925. Nenhuma das versões excluiu uma solução admissível. Manter o varrimento geral para grupos maiores. Sem alteração de serviços, sem medir inferência nem aprendizagem.
