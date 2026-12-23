# NEO: uma validação de proveniência para verificação e reparação de prática

## Falha reproduzida

Na referência `4b85191b547fce7af2358ec22151f87c34e3cbdf`
(PR #20), `evolution.check_packs()` pode aceitar exercícios com
respostas corretas mas sem a proveniência do gerador determinístico.
Uma chave de domínio em falta pode lançar uma exceção em vez de devolver
`review`. Na reparação, o parser JSON normal aceita chaves repetidas
(a última vence) e floats não finitos; a comparação por igualdade aceita,
por exemplo, o inteiro 32 e o float 32.0 como iguais. Reescrever esse
documento como "apenas labels" pode normalizar ou descartar dados
não autorizados.

A candidata partilha o mesmo `parse_pack` e `verify` nos dois
percursos. Rejeita JSON ambíguo (incluindo valores não finitos por
overflow de expoente), verifica seed, domínio, quantidade, prompts
regenerados, unicidade, tipos e valores não-label, e exige concordância
da referência determinística. Só a diferença de resposta pode continuar
para a reparação já existente, com cópia, gate, teste e rollback.
Os casos inválidos ficam em revisão, sem escrita; não se arquiva ou
admite qualquer lote ao treino. Nenhuma alteração a locks, cadência,
recursos, modelos ou autorização operacional.

## Evidências

Mesmos ficheiros fonte da referência e da instalação Windows verificados
byte a byte pela soma SHA-256, antes do ensaio:
- evolution.py: `6f1a658653e1ee2abeec31279fbaec28a2403b43925565fd55c91e3a2ffeb440`
- remediation.py: `81ee10619bd2578c789effac3587fee0fb496629c8f8992139c65da6980e7a6c`

Testes públicos sintéticos, 12 categorias negativas em cada domínio:
seed ausente, incorreta ou booleana, domínio ausente, tipos/valores dos
operandos alterados, campo extra, prompt não regenerável, chaves repetidas
no cabeçalho ou na linha, NaN e expoente não finito. Exercitam o verdadeiro
`check_packs` e `repair_labels` com gerador e referência de teste
substituídos exclusivamente no ensaio; não fazem inferência.

| Resultado por passagem (24 controlos negativos únicos) | Referência | Candidata |
|---|---:|---:|
| Aceites erroneamente como checked | 12 | 0 |
| Exceções em check | 2 | 0 |
| Reparações indevidas de documentos inválidos | 10 | 0 |
| Revisão + bloqueio + bytes intactos + sem backup novo | 0 | 24 |
| Lotes saudáveis, sem escrita | 2/2 | 2/2 |
| Labels legitimamente corrigidas, cópia byte a byte | 4/4 | 4/4 |

Scratch Linux x86_64/Python 3.12.16: 18/18 regressões originais
(remediação, split, ciclo) e 4/4 grupos novos na candidata; os 24
subcasos negativos falham na referência. Em Windows, ambiente isolado
sob os locks existentes: 17 grupos, candidata 17/17; a referência tem
as mesmas 24 falhas de subcasos. Cópias dos dois lotes de prática
existentes, com o gerador e trace locais: 30/30 por domínio em ambas as
variantes, `healthy`, hashes originais e cópias inalterados. Nenhuma
publicação de prompts, seeds, respostas de avaliação ou dados desses lotes.

Duas medições alternadas AB/BA do percurso completo
(check + repair em diretório temporário), 30 e 60 repetições da mesma
bateria. P50/P95 em ms (mediana/nearest-rank), em scratch:

| Percurso | Referência 30 | Candidata 30 | Referência 60 | Candidata 60 |
|---|---:|---:|---:|---:|
| Inválido | 0,5394 / 1,6411 | 0,3118 / 0,7353 | 0,5860 / 1,9305 | 0,3214 / 0,9720 |
| Saudável | 0,4070 / 0,6828 | 0,4816 / 1,7794 | 0,4688 / 1,2910 | 0,5899 / 1,6249 |
| Reparação legítima | 1,0089 / 2,3649 | 1,1899 / 2,3176 | 1,1332 / 2,4309 | 1,2881 / 3,0801 |

O custo adicional nos casos válidos é esperado pela regeneração e
validação de proveniência. As medições de inválidos incluem operações
de escrita indevidas da referência; **não são uma aceleração do modelo**.
São 24 controlos únicos repetidos, não novos exercícios aprendidos.

Reprodução isolada: copiar o diretório de evolução da revisão de
referência e da candidata para `baseline/` e `candidate/`;
colocar o mesmo `test_practice_admission.py` nas duas cópias. Executar
`python -B -m unittest -q test_remediation test_operand_overlap test_cycle10 test_practice_admission`
em cada uma e colocar `benchmark_admission.py` junto aos diretórios.
Executar `python -B benchmark_admission.py`; a segunda série usa
`python -B -c 'import json,benchmark_admission; print(json.dumps(benchmark_admission.measure(60),indent=2))'`.
A reprodução Windows adicional precisa dos módulos locais de referência
já existentes; não os descarrega, não altera ou exporta dados.

## Conhecimento verificável

- Uma resposta certa não demonstra a origem do exercício. Validar o
  mesmo contrato antes de permitir uma mutação de labels.
- Contraexemplos: dois campos JSON com o mesmo nome; 32.0 versus 32;
  prompt matematicamente correto mas gerado com outra seed.
- Exercício: gerar 30 linhas de dois domínios; alterar um só elemento
  não-label e verificar que não há escrita, backup ou aprovação.
  Alterar só uma label legítima e provar correção e cópia exata.
- Limites: o gerador local e a referência precisam de proveniência
  confiável; esta validação não prova ausência de sobreposição com
  treino/holdouts, não comprova aprendizagem dos pesos nem avalia
  Morpheus end-to-end. Sem mudança em produção, versão ou promoção.
