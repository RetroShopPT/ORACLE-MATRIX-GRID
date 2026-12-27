# Atribuição emparelhada do terminal de chat (experimental)

Base: PR #60, commit `2373cbd96ca12f166a9041852987303dffdcd01f`.
A qualificação pelo template não prova que o modelo emita o fecho do chat.
Além disso, as marginais de observação (quantas respostas do braço antigo
contêm o chat EOS no payload e quantas do braço novo terminam nele) não
identificam a transição por resposta, nem a identidade do prefixo.

Contraexemplo executável: duas respostas por família. O braço antigo contém
um marcador após os literais 1 e 2; o novo termina após os mesmos literais
ou troca os prefixos. Os relatórios antigos (marginais, scores, razões de
completude e métricas simuladas) são idênticos nos dois cenários; contudo,
existem respetivamente duas ou zero transições com prefixo idêntico por
família. As marginais antigas não são erradas: apenas não distinguem os
cenários.

O adaptador isolado reutiliza a correlação de tickets do PR #55, a avaliação
estrita e o runner intercalado. Usa os mesmos prompts e o mesmo caminho
com e sem o observador adicional. O único EOS experimental é a união do
conjunto original com o chat EOS (qualificação real continua pré-requisito).
O observador distingue cinco categorias exclusivas por família, incluindo
prefixos divergentes ou com controlo antes do marcador. A categoria
`exact_prefix_transition` requer prefixo de tokens idêntico até ao primeiro
chat EOS do braço antigo e ao terminal do novo, sem controlos anteriores.
Pode incluir resposta vazia ou incorreta: não a confundir com resposta certa.
Sem a identidade fornecida pelo produtor desde a submissão, não se pode provar
a atribuição; sem um runtime idêntico e determinístico, não prova causalidade.
Nada muda na avaliação existente, salvo campos adicionais opt-in neste
adaptador; sem integração em produção. Não persiste tickets, texto ou tokens.

## Resultados independentes

Python Linux x86_64; 63 regressões herdadas e 7 novas (70/70).
42 pares de sequências construídas × 2 famílias = 84 controlos estruturais
independentes das respostas de modelos; 84/84 classificações corretas.
40/84 ocorrências simultâneas do chat EOS nos braços são indistinguíveis
quanto ao prefixo usando apenas as marginais. Dois históricos indistinguíveis
têm 2 vs 0 transições exatas por família.
No lote conjunto, todos os campos do relatório sem observador são preservados.
120 rondas alternadas no mesmo lote de 84 pares: P50 1,994249 → 2,286532 ms,
P95 4,488919 → 4,366846 ms. Não prova aceleração; custo P50 adicional e
variabilidade no P95. Métricas do gerador são simuladas, não inferência.
Os dois modos usam o mesmo adaptador experimental; modo desativado
reproduz as marginais da sonda anterior, não executa o driver GPU.

```sh
python -B -m unittest discover -q
python -B bench_terminal_control_pairs.py
```

A tentativa de qualificação do tokenizer real foi novamente adiada antes
do carregamento por indisponibilidade do lease. Sem resultados de
inferência, treino, aprendizagem de pesos, TTFT ou latência do Morpheus.
Não avaliar novamente o candidato V45 nem o holdout rejeitado.
Próximo: retomar qualificação real e só depois a sonda base-only, com
recursos e leases existentes e avaliação emparelhada validada.
Rollback: não usar o adaptador/opt-in ou reverter para o commit pai.
