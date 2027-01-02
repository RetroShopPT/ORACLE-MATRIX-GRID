# NEO — qualificação parcial da extração de campo V42 (29/12/2026)

Hipótese única: a pergunta sintética V42 de extração inclusiva de bits
de um inteiro uint32 admite uma projeção própria verificável.
A largura é hi-lo+1; 0 <= lo <= hi < 32. O resultado é sem sinal,
deslocado para o bit zero. A posição e a largura permanecem na
identidade, mesmo quando diferentes operações dão o mesmo valor.
A frase completa, domínio, família, LSB=0, limites e etiqueta
decimal canónica são obrigatórios. A referência C percorre os bits
de hi até lo, acumulando sem deslocamento de 32 bits.

Exemplos sintéticos: extrair 31..31 de 0x80000000 dá 1;
extrair 31..0 de 0xffffffff dá 4294967295. Alterar bits fora
do campo não altera a projeção; mudar a posição, largura ou
bits selecionados altera a identidade. Não é uma alegação de
existência de instrução bitfield no MC68000.

## Resultado medido, mesmos três ficheiros fixados (WINDOWS-01)

| Fonte | Linhas M68K | Reconhecidas antes | Reconhecidas depois | Desconhecidas depois |
|---|---:|---:|---:|---:|
| V42 banco 1 | 10 000 | 2 500 | 3 000 | 7 000 |
| V42 banco 2 | 10 000 | 2 500 | 3 000 | 7 000 |
| Dataset V1 legado | 1 200 | 0 | 0 | 1 200 |
| Total | 21 200 | 5 000 | 6 000 | 15 200 |

Baseline: projeções nativas, carry16-in1 e substituição de nibble;
4 000 etiquetas das duas últimas famílias novamente verificadas.
Candidato: 1 000 etiquetas adicionais verificadas independentemente,
zero divergências, gramáticas ou etiquetas rejeitadas na família.
Cobertura diagnóstica cumulativa 23,58% → 28,30% (6 000/21 200).
Continuam 15 200 incógnitas bloqueantes e a raiz sem âncora
independente; não se certifica disjunção ou admissão.

### Repetição efetiva na família investigada

Uma leitura agregada adicional dos mesmos dois bancos fixados
encontrou 147 e 160 chaves distintas, respetivamente, das quais
130 aparecem em ambos. União: 177 chaves efetivas para 1 000
linhas (823 linhas além da primeira por chave, 82,3%). Este valor
é específico da projeção posição/intervalo/valor de extração e
destes bancos; não é uma medida de exemplos textuais duplicados,
da distribuição de treino efetivamente consumida ou de contaminação
de um holdout. A separação por identidade conservadora deve
preceder qualquer proposta de conjunto independente.

Tempo agregado da projeção baseline 292,740 ms; candidato com
referência executável 370,527 ms (uma execução, não P50/P95);
o custo adicional é de verificação, não diminuição da latência.
Percurso isolado total 11,577 s incluindo compilação, leitura e
testes; levantamento agregado adicional 1,128 s.
81/81 testes no Linux x86_64 de desenvolvimento e Windows x64:
8 novos e 73 regressões; 6 736 casos sintéticos C novos, mais 1 000
etiquetas locais novas. Não foi um job GRID.

Não se publicam linhas dos bancos, chaves, respostas concretas,
dados privados ou caminhos locais. Nenhum modelo foi carregado,
avaliado ou treinado; nenhum ganho de pesos ou latência Morpheus
demonstrado. Nenhuma alteração de produção, gates ou currículo.
Rollback: descartar a experiência isolada. Próximo passo: medir
a possibilidade de qualificar a disjunção de uma competência
por identidade efetiva e proveniência, sem admitir dados nem
repetir uma candidatura sem evidência; recuperar a auditoria
assim que o lease estiver comprovado.
