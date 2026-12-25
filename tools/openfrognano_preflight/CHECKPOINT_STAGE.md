# Extração retomável — 25/12/2026

**Hipótese:** preservar entradas completas de ZIPs pinados em checkpoints atómicos reduz trabalho repetido quando o gate se fecha. As entradas pequenas são processadas antes das grandes, sem alterar os índices originais do plano.

## Comparação controlada
No mesmo conjunto sintético de três ficheiros, interrompido antes da segunda entrada:
- referência transacional: 7 168 bytes a descomprimir na retoma;
- candidato: 3 072 bytes a descomprimir + 4 096 bytes reaproveitados e revalidados (57,1% menos descompressão; não é uma medição de latência total);
- os três resultados finais são byte a byte idênticos.

26/26 grupos aprovados em ambiente Python independente (0,039 s) e Windows (0,684 s). A revisão da ordenação foi testada e mantém o índice original na retoma. Regressões: corrupção de dados e metadados, mudança da fonte, colisões, cache desconhecida, perda de gate antes de publicação e preservação de lock alheio e runtime existente.

## Resultado real
| Ensaio | Entradas extraídas completas | Resultado |
|---|---:|---|
| Primeira ordem, janela de aproximadamente 8 s | 0/56 | Adiado; primeira entrada 796 268 544 bytes |
| Pequenas primeiro, janela disponível de aproximadamente 46,3 s | 56/56 | Publicação atómica concluída |

Ambos validaram 780 986 837 bytes de ZIPs com SHA-256 pinado; o segundo ensaio extraiu 1 442 369 309 bytes, sem novo download. Tempo do segundo processo 113,13 s incluindo espera pelo gate. O inventário final independente confirmou 56 ficheiros, total idêntico, presença de CLI, ggml-cuda e cuBLAS, sem lock próprio pendente, cache ou diretórios temporários. Não atribuir a conclusão apenas à alteração da ordem: as janelas de recursos eram diferentes. Nenhuma retoma real de entrada foi necessária no segundo ensaio; esta propriedade está demonstrada nos testes sintéticos.

## Limites e segurança
O candidato não executa binários. A fonte é revalidada integralmente em cada tentativa. Os checkpoints são considerados parte de um perfil local confiável: SHA-256 e CRC detetam corrupção acidental, não autenticam alterações hostis simultâneas de payload e metadados. Uma interrupção abrupta que deixe lock ou temporários inesperados requer revisão; não há garantia de recuperação automática de um crash de máquina. Sem alteração de gates ou produção, sem treino, sem promoção.

**Próximo passo:** verificar identidade dos binários e executar apenas uma sonda CLI/CUDA isolada, com lease real e margem previamente confirmada. Só após compatibilidade comprovada avançar para os pesos OpenFrogNano Q4 fixados e benchmark independente. Não repetir download nem extração.
