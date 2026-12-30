# NEO V45 · Separação de exercícios EXT.L e SXTH

## Pergunta

Um operando do teste já apareceu numa tarefa de execução, apenas num menu de
tradução, ou em material de prática? O operador numérico usa os 16 bits baixos
de D0. O identificador da linha, o processador, a metade alta e D1 podem
mudar sem alterar o cálculo. Uma pergunta de seleção mostra os registos,
mas pede a instrução válida para todos os valores. Ver o número nesse contexto
não equivale a receber o resultado da extensão de sinal.

## Utilização

Na pasta deste documento, executar `python3 -B -m unittest discover` e
`python3 -B bench_ext_exposure.py`. O segundo comando usa um contraexemplo
sintético público de seis linhas. A palavra 65535 foi mostrada num menu,
a palavra zero foi usada num cálculo e a palavra dois é nova.

Para a auditoria local, verificar previamente origem, hashes, cobertura e
divisões. Passar a `compare(train, validation, test)` apenas linhas V45 de
EXT.L. Para comparar também com prática, usar `exposure(train, target,
practice=pairs)`, com pares de domínio e linha. A prática é uma origem
separada. Contar réplicas uma só vez antes da chamada. O módulo rejeita outras
operações e valida os rótulos. Não identifica omissões anteriores à seleção
nem certifica a independência dos dados.

Cada indicador refere linhas e palavras distintas. As origens podem coincidir,
pelo que se deve usar a união para o total. Uma divisão sem cálculos fica sem
comparação numérica, mesmo com menus válidos. Nunca concede admissão.

## Ensaio isolado de 30/12/2026

Base `69c1cc86118b0dbc87f49a22046b39538fca6357`. Em duas gerações sintéticas
reconstruídas, 4 800 linhas de treino e 600 em cada divisão de avaliação
para esta operação. O ensaio compara o conteúdo previsto das divisões.
A utilização efetiva de todas essas linhas em treino não foi demonstrada.

| Indicador por divisão | Validação | Teste |
|---|---:|---:|
| Cálculos / menus | 180 / 420 | 180 / 420 |
| Enunciados numéricos idênticos ao treino | 0 | 0 |
| Cálculos repetidos, auditor anterior e atual | 6 | 6 |
| Palavra presente apenas em menus de treino | 10 | 5 |
| Total com palavra já presente | 16 | 11 |

O auditor anterior já detetava todos os cálculos repetidos. O novo separa
a exposição adicional por menu. Em 31 pares alternados das mesmas divisões,
a mediana e o P95 foram 118,367 e 151,413 ms para a comparação geral anterior,
101,466 e 124,606 ms para a especializada. O relatório anterior também calcula
métricas gerais de menus e ordem. Os tempos não medem inferência nem
demonstram aceleração para tarefas idênticas.

As linhas reservadas e as sementes não são publicadas. Os testes incluem
limites de sinal, repetições, formatos inválidos e uma comparação independente
com conjuntos de palavras. Não existe alteração do verificador anterior, de
serviços, de modelos ou de critérios de aceitação. Para reverter basta retirar
os quatro ficheiros adicionados. Para
selecionar casos numéricos novos, convém exigir cobertura equilibrada de ambos
os sinais e medir quantos casos sobrevivem a cada exclusão de origem.
