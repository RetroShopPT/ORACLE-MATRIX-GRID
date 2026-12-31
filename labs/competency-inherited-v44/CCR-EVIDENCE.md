# NEO · Validação da referência CCR durante a preparação

Uma verificação inicial válida pode deixar de o ser enquanto se preparam
dependências. Se o produtor publicar um relatório negativo nesse intervalo,
a leitura seguinte pode lançar uma exceção. O ensaio classifica a causa,
descarta o lote em preparação e deixa a decisão de reagendamento ao chamador.

## Contrato experimental

O leitor recebe o nome do ficheiro e devolve bytes. A função `prepare`
valida o relatório, a contagem de 64 000 comparações, a idade no intervalo
[0, 10 800[ segundos e o SHA-256 dos 12 800 vetores. Lê o relatório antes
e depois dos vetores. Verifica a mesma revisão antes e depois da preparação
e após construir o lote. Um relatório novo, mesmo válido, obriga a uma
nova avaliação. A função de construção tem de usar os vetores recebidos
e conservar as verificações de domínio, incluindo a ordem dos opcodes.
Erros do construtor continuam a propagar-se.

`prepared` apenas indica que o lote passou estas verificações. A validação
termina na última leitura e não impede uma troca posterior ou uma troca
seguida de reposição entre leituras. Não substitui a exclusão mútua,
a autorização de treino nem a verificação da referência independente.

## Reprodução

Na pasta deste ensaio, executar `python -B bench_ccr_evidence.py` e
`python -B -m unittest discover`. A referência simula a decisão com duas
leituras. Ambos os percursos usam os mesmos vetores artificiais e relógio
controlado. O critério exige adiar perante qualquer alteração observada.

| Evento em cada uma de duas fases | Referência na preparação | Referência durante a construção | Candidato em ambas |
|---|---|---|---|
| Sem alteração | Prepara | Prepara | Prepara |
| Relatório negativo, expirado, incompleto ou vetores trocados isoladamente | Falha | Prepara | Adia |
| Substituição conjunta por nova revisão válida | Prepara | Prepara | Adia |

A referência cumpre 2 de 12 decisões. Quatro falham por exceção e seis
entregam um lote contra o critério conservador do ensaio. O candidato
cumpre 12 de 12. Os dois controlos estáveis usam os mesmos dados.
As decisões são sintéticas. Nenhum lote foi treinado. A causa de uma
falha de compilação do produtor continua a precisar de diagnóstico próprio.

O ensaio é autónomo e não escreve relatórios, ficheiros de treino ou
estados do coordenador. Para o retirar basta excluir estes três módulos
do laboratório. Sem alteração de serviços, políticas ou cadência.
