# Verificação da identidade de modelos: tolerância a timeout do catálogo

## Hipótese

Um timeout transitório na leitura local do catálogo pode interromper a
verificação de um modelo mesmo com manifesto e payload válidos. A leitura
do catálogo é independente do cálculo SHA-256. A alteração experimental
permite uma única repetição de uma leitura que lança `TimeoutError`,
sem repetir o hash ou aceitar identidade ambígua. O chamador continua
responsável pelo lease, prazo e guardas de prioridade e recursos.
A verificação do payload mantém-se obrigatória e a confirmação final do
digest continua a ser necessária. Não há cache persistente de hashes.

## Teste controlado

Com catálogo estável e um timeout simulado após o hash, o percurso de
leitura única falha; o novo percurso termina com a mesma identidade,
uma única verificação do payload e três leituras do catálogo (uma inicial,
uma final que falha, e uma final bem-sucedida). Dois timeouts, digest
alterado, entrada ausente/duplicada, resposta inválida, perda de lease
ou corrupção real continuam a impedir a admissão.

26 testes aprovados (12 regressões existentes, 14 novos), em três
execuções isoladas: ambiente independente, Windows e Linux.
O teste Linux foi direto, não despachado pelo GRID.

## Evidência do modelo local

Meta Llama 3.1 8B, Q4_K_M: cinco blobs, 4 920 753 328 bytes,
manifesto aninhado e payload SHA-256 verificados. Tentativa de referência:
timeout em 55,55 s, sem confirmação. Nova tentativa com leitura limitada
e guardas: confirmada em 25,407 s, com ambas as leituras bem-sucedidas
à primeira. O incidente não foi reproduzido na segunda execução; não
atribuir a diferença temporal à correção nem afirmar melhoria de latência
de inferência. A recuperação após timeout foi comprovada apenas pelo
teste controlado. A identidade é pontual, não uma garantia contra
alterações futuras.

## Limites e próximos passos

Sem inferência, treino novo, alteração de routing ou promoção. Revalidar
as identidades e recursos antes da comparação Qwen/Llama no mesmo motor,
percurso e holdout congelado. O código é experimental e pode ser removido
sem alterar o verificador anterior. Não integrar em produção sem gates.
