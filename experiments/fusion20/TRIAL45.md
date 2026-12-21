# ARM64 v45 — execução fresca pré-registada, 21/12/2026

## Hipótese e condições

Testar o adaptador QLoRA fresco definido no pré-registo GROUP45, sem importar pesos de qualquer candidato especializado anterior, medindo os mesmos prompts e condições antes/depois. Verificar os hashes locais do protocolo, manifesto, gerador, referência, dependências e três conjuntos; o teste não é analisado nem tokenizado pelo modelo antes da passagem da validação. Parâmetros imutáveis: 84 linhas, uma época, lote 2 (42 passos), NF4, r4/alpha8, q/v, 5e-5, seed 261219, avaliação greedy de 28 linhas em lotes 4, máximo 16 tokens, porta de +2 respostas e zero regressões.

## Execução observada (Windows)

| Etapa | Resultado |
|---|---|
| Admissão ao lock XLD existente | 42 tentativas, 30,891 s |
| Carregamento do modelo local fresco | 7,796 s |
| Inferência de referência na validação | Concluída, agregado não persistido pela primeira implementação |
| Treino | **24/42 passos**, 48/84 apresentações |
| Interrupção | Proteção de recursos (`resource_gate`) |
| Validação pós-treino | Não executada |
| Abertura/modelo no teste | Não |
| Adaptador guardado/promovido | Não |

A primeira implementação interrompeu de forma conservadora no limite adicional de avaliação/treino (temperatura >=70 C, VRAM livre <600 MiB ou falha da proteção existente). A causa específica não ficou gravada no relatório original, pelo que não é possível determinar qual das três condições ocorreu. A telemetria observada **depois** da saída foi 63,90 C e 4.415 MiB livres, não demonstra a causa da interrupção. O passador do lock libertou o recurso; o worker original voltou a concluir relatórios sem intervenção. O processo remoto terminou em 92,22 s (inclui espera, arranque e carga); não é tempo de treino completo.

Não se declara ganho de precisão ou latência. O treino parcial não constitui candidato avaliado e não foi reexecutado. O teste congelado permanece intacto. A primeira versão do código executada ficou preservada localmente, assim como o relatório original, sem alterá-lo.

## Correção da instrumentação experimental

A primeira execução mostrou uma falha de observabilidade: o agregado da referência só era guardado depois da candidata, e o motivo de recursos era genérico. A correção guarda o agregado da validação antes de iniciar treino, identifica temperatura/VRAM/proteção partilhada e regista a última amostra e passos quando há interrupção. Não altera as políticas, limites, passagem da validação ou conjunto. Esta alteração foi testada de forma isolada e **não voltou a executar a hipótese interrompida**.

- 8 testes novos antes do ensaio (50/50 no conjunto), incluindo bloqueio do teste, perda de resposta anterior, treino parcial, hashes e diário de teste uma vez.
- 2 testes adicionais após a correção (52/52), incluindo preservação do agregado em interrupção e causa/amostra de recursos simuladas. Estes são testes da instrumentação, não execução de modelo.
- Código experimental e testes publicados na branch existente. Não se alterou o worker, modelos em produção, tarefas, privilégios ou versões. As duas filas práticas de 30 linhas continuam separadas.
- O agendador local de dez minutos mantinha resultado operacional 0 e IgnoreNew com novos adiamentos por lock ocupado; NATS continuava sem pendentes e com recuperação e rejeição de duplicado em simulação. A limitação de sessão interativa permanece.

## Próxima hipótese

Implementar checkpoints experimentais duráveis que permitam retomar uma sequência de treino **exatamente** no passo seguinte (pesos LoRA, estado do AdamW, RNG, ordem fixa e hashes), sem repetir passos e sem abrir teste. Testar primeiro interrupção/retoma determinística num modelo sintético, verificando recuperação do último checkpoint consistente, e medir o custo. O ensaio parcial atual não tem checkpoint e não pode ser retomado; não alterar o seu relatório nem repetir automaticamente a mesma execução. Qualquer nova execução deverá ter pré-registo próprio e preservar o teste ainda intacto.
