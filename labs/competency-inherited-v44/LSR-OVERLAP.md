# LSR.W #1 · Margem entre ciclos

Na simulação LSR.W, contar segundos livres apenas após a publicação do coordenador sobrestima a margem. Excluir todo o intervalo previsto para a avaliação que intersecte um treino, mesmo se o treino começar depois da avaliação arrancar. O fim do relatório menos a duração estima o início do treino. Uma lacuna entre relatórios não prova que o lease esteja livre.

## Método

A função pura `replay` recebe uma série consecutiva de ciclos e de
relatórios técnicos. Não lê ficheiros, não inicia trabalhos e não emite
autorizações. O chamador verifica a origem dos registos, a existência de
uma segunda leitura com espera de 75 s dentro do lock e a cobertura das
fronteiras. A função rejeita ciclos ausentes, relatórios com saltos de ID,
durações inválidas e cobertura final insuficiente.

Comparam-se os mesmos ciclos numa grelha de segundos inteiros. A primeira
coluna de resultados admite o início após o último registo do coordenador,
com 1 s adicional. A segunda desconta a ocupação estimada do especialista
com 1 s extra de cada lado. Os intervalos são semiabertos.
Um trabalho que termina exatamente no início do intervalo protegido cabe.
Um trabalho que entra nesse intervalo durante a execução é excluído.

Em 24 ciclos diferidos consecutivos, a espera do coordenador cobriu toda
a janela original. Na simulação posterior à segunda leitura, reservando
10 s no fim do ciclo, obtiveram-se os seguintes limites.

| Orçamento | Ciclos com margem aparente | Sem sobreposição conhecida |
|---|---:|---:|
| 100 s | 0 | 0 |
| 60 s | 24 | 1 |
| 45 s | 24 | 2 |

Não somar inícios alternativos como trabalhos. Estes números dependem da
amostra e das margens escolhidas. O limite de tempo do avaliador é
verificado entre operações e pode ser excedido. Nenhuma destas alternativas
justifica alterar a política ativa. Não se mediu qualidade do modelo.
Os dados operacionais ficam exclusivamente na auditoria local.

Executar `python -B -m unittest test_lsr_overlap` nesta pasta. A referência
independente enumera os instantes em milissegundos em 5 000 casos sintéticos.
