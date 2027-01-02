# NEO / NEBU — avaliação real, interrupção e diagnóstico (23/12/2026)

Hipótese: avaliar Llama 3.1 8B contra Qwen2.5-Coder 7B no mesmo motor,
percurso e holdout congelado. Referência de código do protocolo 4:
`bd6bbe59b823dd84bd7ea3c738b2a232e8056934`. Esta é evidência experimental,
não uma mudança de routing, modelo estável, gates ou versão.

## Ensaio real

Motor Ollama 0.40.23, quantização Q4_K_M, GPU, contexto 1024, temperatura
0, limite 96, primeiro pedido frio e seguintes residentes, keep-alive 30 s;
mesma suite de 24 casos, nunca admitida ao treino. Identidade e revisões
confirmadas pelos manifestos do motor, sem novos downloads. Qwen verificou
24 snapshots anteriores e 24 posteriores; os snapshots posteriores
reportaram size = size_vram = 4 576 090 520 bytes e o contexto solicitado.
As amostras não constituem prova da execução GPU em todos os instantes.

| Métrica | Qwen2.5-Coder 7B | Llama 3.1 8B |
|---|---:|---:|
| Casos admitidos no checkpoint | 24 | 0 |
| Conclusão terminal | 24/24 | não avaliada |
| Exactidão total | 4/24 | não avaliada |
| M68K / ARM64 | 0/8 / 0/8 | não avaliada |
| Programação / aritmética em PT | 0/4 / 4/4 | não avaliada |
| TTFT P50 / P95 (ms) | 63 / 313 | não medido |
| Total P50 / P95 (ms) | 125 / 360 | não medido |
| Tokens/s mediana | 74,803 | não medido |
| Percurso completo Qwen incl. telemetria e descarga (s) | 24,39 | — |

Qwen: 20 inteiros errados, nenhum resultado incompleto. O primeiro pedido
frio levou 5843 ms de tempo total. Isto mede o percurso experimental,
não a latência do Morpheus desde o dispositivo do utilizador, nem qualidade
geral de português, nem melhoria dos pesos.

Llama: interrupção no primeiro pedido (*ProbeInterrupted*), nenhum caso
admitido. A camada supervisora guardou só o tipo exterior da excepção;
o subtipo e duração da falha ficaram indisponíveis. Não concluir que o
modelo está errado, mais lento, ou que o motivo foi necessariamente um
timeout de carregamento. O comparador exige ambos os relatórios completos;
não existe comparação válida nem ranking. O checkpoint completo Qwen
mantém-se válido, o prefixo Llama vazio permanece pendente.

A quarentena durável impediu uma tentativa automática seguinte. Os locks
foram preservados. A recuperação existente foi aplicada só depois de
confirmar PID ausente e três amostras de ambos os motores vazios e GPU
ocioso; o marcador foi arquivado, não apagado à força. Não se reiniciou
qualquer serviço. O impacto sobre latência interativa durante a
quarentena não foi medido.

## Correção experimental: evidência redigida de falha

A perda do subtipo impede distinguir uma interrupção de transporte de um
problema de formato. `probe_failure.transport_failure_record` mantém o
subtipo permitido e o tempo medido já presentes em ProbeInterrupted,
sem o identificador do caso, prompt, resposta, seed ou mensagem da
excepção. Campos inválidos/desconhecidos tornam-se não observados.
Nunca pontua a resposta, retoma, desbloqueia, descarrega ou decide
recuperação. O chamador deve persistir este registo localmente **antes**
de propagar a excepção; ainda não foi integrado no lançador ativo.

Mesmo caminho de probe sintético, erros de timeout, JSON inválido, erro
API, HTTP 503 real em loopback, falta de terminal e chunk incompleto:
referência preserva 0/6 subtipos; candidato 6/6, sem admitir a resposta
interrompida. Checkpoints conservam 0 ou 3 casos anteriores conforme
a posição do erro; não são confundidos com respostas incorretas. Campos
malformados e tipos de excepção distintos testados. 55/55 testes antes,
59/59 depois, tanto no ambiente isolado de Linux como no suplementar.
Sem mudança de gates, treino, promoção, versão ou instalação.

```sh
cd labs/model-eval
python -B -m unittest -q
python -B -m unittest -v test_probe_failure
```

Próximo passo: diagnosticar a interrupção inicial Llama sem repetir
indiscriminadamente. Reutilizar o checkpoint protocolo 4, verificar
a disponibilidade e lease, manter consumo e prioridade interativa,
registar causa e timing redigidos do transporte, e só concluir
comparação depois de ambos os relatórios válidos. Não misturar sessões
para latência nem resultados anteriores de protocolos distintos.
