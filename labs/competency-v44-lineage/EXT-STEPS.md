# Diagnóstico de EXT.W por sinal

Ensaio isolado de instrumentação. O objetivo é distinguir exatidão da palavra e primeira divergência observável. A comparação usa o mesmo valor final nas duas modalidades. Não foram geradas respostas de modelo.

## Protocolo

1. Revalidar a linhagem, manifestos, artefactos e projeção por operando. Excluir os bytes EXT.W de treino, validação e teste dos quatro lotes da linhagem e de três lotes seguintes da mesma competência. Incluir na exclusão dois painéis de controlo, a reserva, o painel inicial e as duas revisões. O âmbito da separação limita-se a esses dados.
2. Passar o conjunto de bytes excluídos a `pairs`. Para cada par, os dois operandos só diferem no bit 7. Uma colisão elimina o par. Fixar os casos antes de avaliar. Repetir a verificação de sobreposição sempre que mudar a linhagem.
3. Verificar a palavra sem sinal contra uma referência independente. A instrução é descrita em [M68000PRM, EXT](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf#page=210). Por exemplo, para 0x80 a sequência esperada é (128, 1, -128, 65408). A extensão com zeros dá 128, que está errado. Para 0x7F os dois métodos dão 127.
4. Usar `compare` sobre quatro inteiros observados. O primeiro resultado vê apenas a palavra. O segundo compara os passos por ordem. O rótulo identifica a primeira discrepância declarada, sem inferir a causa interna. Uma resposta curta só admite `grade` com um inteiro e fica sem diagnóstico dos passos. Registar rejeições de formato separadamente.
5. Para reproduzir a injeção, partir de cada sequência válida e inverter o bit menos significativo de um campo de cada vez, mantendo os outros intactos. Incluir o controlo sem alterações. Executar `python -B -m unittest -q` nesta pasta e repetir com `-O`.

## Resultado em staging

Foram excluídos 101 bytes distintos. Restaram 51 pares completos. A referência C confirmou 102/102 palavras. O controlo com extensão por zeros errou em 0/51 positivos ou nulos e 51/51 negativos.

| Verificação | Apenas palavra | Com passos |
|---|---:|---:|
| Palavras finais incorretas entre 408 mutações | 102 | 102 |
| Mutações com primeira divergência localizada | 0 | 408 |
| Mutações detetadas com palavra ainda correta | 0 | 306 |
| Falsos alertas em 102 controlos | 0 | 0 |

Cada sinal teve 51 mutações por campo. Os testes locais adicionais cobrem alterações simultâneas e todos os bytes com três padrões nos bits superiores. Os casos são sintéticos e reservados à avaliação. O ensaio não mede latência de inferência nem ganho de pesos. Um futuro teste de geração direta contra geração por passos necessita de um candidato elegível e dos mesmos pares disjuntos nas duas modalidades.
