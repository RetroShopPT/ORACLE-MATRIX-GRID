# LSR.W · Verificação de um bloco adicional

Na retoma de LSR.W com um único recibo novo, verificar a cadeia completa uma vez e comparar o campo previous da última linha validada com o resumo anterior permite confirmar ambos os pontos de retoma. Exigir também os hashes externos dos ficheiros completos, incluindo o novo, porque os metadados não fazem parte da cadeia dos resultados. Ler uma única cópia imutável de cada ficheiro.

## Condições de utilização

O chamador valida o plano, a ordem de entrada e a origem independente dos
hashes. Fornece os bytes dos recibos por ordem, os valores anteriores
`prior_pins` e `prior_tip`, mais `new_pin` e `new_tip` recolhidos na
publicação. Se faltar algum valor externo, conservar o bloco e investigar.
Este leitor não autoriza repetir a avaliação, adotar um ficheiro inesperado
ou avançar o cursor de produção.

A verificação do último resultado reconstrói todas as ligações do início
ao fim e confirma a cronologia dos metadados. O último campo `previous`
já foi comparado com a cadeia reconstruída. Uma segunda descodificação
apenas do último recibo permite confrontá-lo com o checkpoint anterior.
Antes de 600 casos, o resultado global permanece oculto.

## Comparação reproduzível

Executar `python -B -m unittest discover` e `python -B bench_lsr_extension.py`.
A referência aplica o verificador de recibos ao prefixo e ao conjunto alargado.
O candidato usa a mesma entrada em memória. Em 24 repetições alternadas
das 29 transições sintéticas, a mediana passou de 31,500 para 16,122 ms
e o P95 de 36,235 para 17,148 ms por série. As duas variantes concordaram
em todas as transições. Foram descodificados 899 recibos por série na
referência e 493 no candidato, contando a segunda leitura do último recibo.

Os testes incluem discrepância de âncora, alteração de telemetria, quebra
da ordem, chave duplicada, marca de ordem de bytes e sobreposição temporal.
Os tempos excluem disco, aquisição de recursos e inferência. O módulo
é opcional e não altera o verificador existente. Para reverter a experiência,
deixar de invocar a função e manter os recibos originais.
