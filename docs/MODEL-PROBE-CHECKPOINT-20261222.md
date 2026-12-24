# Retoma local do benchmark exact-answer (experimental)

## Problema e hipótese

O benchmark interrompe correctamente quando o guard de recursos/lease falha,
mas o relatório só é criado depois do último caso. Uma interrupção ao fim de
sete respostas obriga a repetir essas sete no próximo ensaio. A hipótese é
persistir apenas a evidência agregável de cada caso concluído, preservando a
separação de avaliação e treino, sem relaxar nenhum gate.

## Resultado reproduzível

Um motor HTTP simulado devolve os inteiros do conjunto sintético de teste
(24 perguntas distintas, seed de teste publicado, diferente do holdout local
privado). O mesmo guard interrompe ao fim de sete pedidos e a segunda execução
retoma o trabalho. Referência sem checkpoint: 7 + 24 = 31 pedidos. Candidato:
7 + 17 = 24 pedidos, sem repetição dos sete casos já persistidos (menos 22,58%
de pedidos neste cenário). Os 24 resultados finais são idênticos no mock;
isto **não é ganho de qualidade do modelo, de treino, nem de latência real**.

Validação: 9 testes de retoma/negativos (inclui controlo baseline), 15 grupos
do probe existente, 8 grupos do comparador existente. PASS no ambiente
independente Python, no Windows (lease existente + guard) e no Linux
(setup lock existente + worker idle; teste directo, não job GRID expedido).
Sem inferência real, sem mudanças de produção, currículo, gate ou versão.

## Contrato de utilização

O chamador deve possuir o lease autorizado, verificar a capacidade, as pausas,
a prioridade interativa e a identidade/hash real do modelo e motor. Criar uma
base SQLite **local de avaliação** (não publicar nem admitir ao treino);
a identidade deve fixar nó, revisão do motor, SHA256 verificado do modelo,
dispositivo e configuração efectiva de execução. Exemplo de API, sem dados
do holdout local:

```python
with ProbeCheckpoint(local_path, verified_identity) as cp:
    report = run(loopback, model, backend, local_seed,
                 live_resource_guard, checkpoint=cp)
```

Não alterar o percurso, a configuração, o modelo ou o conjunto congelado ao
retomar; incompatibilidades, ficheiros existentes inválidos ou prefixos
corrompidos falham sem sobrescrever dados alheios. As respostas e prompts não
são persistidos. Os resultados ficam numa transacção por caso; se o processo
morrer entre a resposta e a gravação, **esse** caso pode ser repetido. Um
checkpoint não é um lock distribuído; uma única execução com lease externo
é obrigatória. Escritores de prefixo obsoleto são rejeitados pela chave única.

Se os casos vierem de múltiplas sessões, a precisão sobre o conjunto
congelado permanece disponível, mas as latências por caso do relatório
final, percentis e tokens/s são anulados (tempos originais só na base local).
O comparador existente não produz pares de latência nesses relatórios.
Não utilizar tais resultados para comparar velocidade ou recomendar
alteração de routing; para isso é necessário um ensaio contínuo comparável.
Uma retoma de um relatório já completo não executa pedidos adicionais.

## Próximo passo

Executar baseline Qwen e Llama 3.1 8B com identidade e recursos verificados
no mesmo nó, motor, percurso e parâmetros. Ainda não existe resultado de
inferência deste candidato. Não usar os casos de avaliação para treino.
O mecanismo permanece experimental; não foi activado na automação local.
