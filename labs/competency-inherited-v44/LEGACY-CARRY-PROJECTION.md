# NEO — qualificação parcial da gramática antiga de carry (29/12/2026)

Hipótese única: a pergunta sintética V42 de carry-out de 16 bits com
carry-in 1 tem uma projeção própria verificável, distinta de ADD.B C.
A projeção elimina bits superiores a 16 e normaliza a ordem dos dois
operandos; o resultado é o bit 16 da soma alargada com carry-in 1.
Exige domínio, família, frase completa, valores uint32 e etiqueta
decimal canónica. A referência C percorre 16 bits, sem usar a soma
alargada do candidato. 255+1 mostra que carry de 8 e 16 bits não
são equivalentes; o carry-in também não deve ser omitido.

## Resultado medido, mesmos três ficheiros fixados (WINDOWS-01)

| Fonte | Linhas M68K | Reconhecidas antes | Reconhecidas depois | Desconhecidas depois |
|---|---:|---:|---:|---:|
| V42 banco 1 | 10 000 | 500 | 1 500 | 8 500 |
| V42 banco 2 | 10 000 | 500 | 1 500 | 8 500 |
| Dataset V1 legado | 1 200 | 0 | 0 | 1 200 |
| Total | 21 200 | 1 000 | 3 000 | 18 200 |

Dois mil resultados reais conferidos com a referência C independente,
zero divergências, zero gramáticas ou etiquetas rejeitadas na família
selecionada. Por banco: 1 000 chaves de carry16 distintas, com 982 e
978 pares de byte baixo distintos, respetivamente (não somar como
exemplos únicos interbancos). Estes pares são apenas um indicador
conservador de transferência, não equivalência semântica a ADD.B,
nem autorização de exclusão/admissão. Não se alterou a capacidade
ADD.B anterior nem se certificou disjunção.

O diagnóstico anterior reconhecia 1 000/21 200 (4,72%) e o candidato
3 000/21 200 (14,15%); 2 000 de 20 200 incógnitas foram esclarecidas.
Mantêm-se 18 200 incógnitas bloqueantes e a raiz sem avaliação independente.
Sem selecionar casos, admitir novos dados ou alterar gates/currículo.

Na mesma leitura de cada fonte, tempo agregado da projeção anterior
167,256 ms, candidato com verificação executável 249,772 ms. Resultado
de uma execução; custo adicional da validação, não ganho de latência.
Percurso total isolado 8,764 s (inclui compilação, testes e leitura).
65/65 testes no Linux x86_64 de desenvolvimento e Windows x64, dos
quais 8 novos e 57 regressões; 4 160 casos sintéticos C, mais 2 000
verificações locais de etiquetas. Zero falhas. Não foi um job GRID.

Não se publicam linhas ou respostas concretas dos bancos, chaves,
seeds de avaliação, dados privados ou caminhos locais. Nenhum modelo
foi carregado, treinado ou avaliado; nenhum ganho de pesos/latência
Morpheus foi demonstrado. Produção inalterada; rollback: descartar
a experiência isolada. Próxima hipótese: qualificar outra gramática
V42 com testemunha independente, mantendo desconhecidos bloqueantes
e prova de proveniência antes de qualquer proposta de holdout.
