# NEO · Pares de LSR.W #1 com resultados por bloco

Em LSR.W #1, cada par contribui duas vezes quando se somam as contribuições das duas extremidades. Consumir em conjunto as duas linhas de um par interno e limitar o parceiro externo aos estados possíveis do respetivo bloco estreitou 7869 de 30000 intervalos sintéticos sem excluir nenhum extremo possível. O intervalo pode continuar conservador e só deve ser calculado com todos os recibos verificados.

## Método

A métrica é a variação do número de pares com as duas respostas corretas.
Cada linha está num dos quatro estados de acerto conjunto dos dois sistemas.
Para cada bloco, a programação dinâmica distribui as contagens disponíveis
pelos pares internos e pelas extremidades de pares externos. Cada par interno
consome duas linhas e vale duas vezes a sua variação. Num par externo,
cada bloco vê apenas os estados possíveis na outra ponta. Esta relaxação
pode reutilizar o mesmo parceiro e alargar os limites. Qualquer distribuição
real continua admissível em todos os blocos. Por isso, somam-se primeiro
os extremos locais e divide-se por dois, arredondando para dentro para
valores inteiros. Interseta-se o resultado com o intervalo anterior.

No primeiro exemplo divergente há quatro blocos de duas linhas, com um
par interno em cada bloco. A referência acerta 0, 0, 1, 1 linhas e o candidato
nenhuma. O intervalo anterior admite perder um par. O novo devolve [0, 0],
pois o único acerto de cada um dos últimos dois blocos nunca completa um par.

## Validação independente

Executar `python -B bench_lsr_partner.py` e `python -B -m unittest discover`
nesta pasta. A referência é `_interval` de `lsr_pair_delta.py`. A enumeração
direta de quatro estados por linha, com oito linhas em cada uma de três
ordens, dá 196 608 atribuições agrupadas em 30 000 resumos observáveis.
Os dois métodos recebem exatamente os mesmos resumos.

| Resultado | Referência | Com parceiros |
| --- | ---: | ---: |
| Ambos os extremos exatos | 21 621 | 29 476 |
| Sinal estritamente determinado | 11 952 | 15 136 |

Em 524 grupos o novo intervalo ainda difere dos extremos exatos. Nenhum
intervalo alargou. Em 60 simulações adicionais com 30 blocos de 20 linhas,
5 intervalos estreitaram e todos incluíram a variação observada. Aqui só
se conhece uma atribuição por simulação. O ensaio pequeno não estima
a taxa de melhoria na escala real.

A função `partner_delta` valida os recibos e devolve `None` para um prefixo
incompleto. A avaliação é isolada e não modifica a recolha, o treino
ou os critérios de promoção. Estes resultados medem a análise dos recibos.
A precisão do modelo permanece por avaliar.
