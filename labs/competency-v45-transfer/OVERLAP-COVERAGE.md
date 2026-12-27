# NEO — cobertura experimental de múltiplas fontes

Continuação dos ensaios de sobreposição retomável e validação de journals.
A soma das contagens de cada fonte pode contar várias vezes o mesmo ID
ou confundir uma réplica com uma fonte independente. Também pode contar uma
fonte parcial como concluída. A função experimental agrega as uniões de
IDs exatos, numéricos e combinados, no mesmo pool/engine, valida os pins e
identidades de cada tip e recusa identificadores ou SHA de fonte repetidos.
Não revalida um journal completo; exige que o chamador já o tenha validado,
fixado a identidade da fonte e lido o tip de forma independente. Não afirma
cobertura universal, disjunção, autorização de treino nem ganhos de pesos.

## Regressão e comparação

`python -m unittest -q test_overlap_coverage test_overlap_journal test_resumable_overlap test_numeric_overlap test_numeric_overlap_reference`

42 testes aprovados (12 novos), Python 3.12 em ambiente isolado.
Seis cenários sintéticos: sobreposição entre duas fontes, fonte parcial,
réplica, pool incompatível, pin inválido e controlo. A soma de contagens sem
validação responde corretamente a 1/6; a agregação verificada a 6/6.
120 pares alternados: P50/P95 por seis casos 0,053/0,100 ms na referência;
0,160/0,276 ms na candidata. O custo adicional é esperado, pois a referência
omite validação. Não é uma melhoria de latência nem mede leitura, scan,
inferência, treino ou dados reais. O objetivo é precisão da contabilização
e rejeição de recibos fora do âmbito.

Só código e fixtures sintéticos. Sem integração, alteração de gates,
da fila, dos dados, da cadência ou promoção. Rollback: não utilizar este
módulo opcional em experiências; os journals e o scanner anterior permanecem
inalterados.
