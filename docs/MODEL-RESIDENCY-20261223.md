# NEO / NEBU — contrato de residência para comparar modelos (23/12/2026)

## Evidência e hipótese

O ensaio local Qwen/Llama, com o holdout congelado e o percurso experimental
Ollama, adquiriu o lease autorizado. Qwen completou um caso, incorrecto,
em 5734 ms. A guarda recusou o pedido seguinte por margem inicial insuficiente;
o modelo experimental não aparecia residente na consulta do serviço. Llama
não chegou a ser chamado. O checkpoint parcial mantém-se intacto. A ausência
de uma política explícita de residência no probe pode contribuir para esta
situação, mas a causa física da variação de VRAM não está demonstrada.

Não se pode comparar a velocidade ou precisão dos dois modelos com um único
resultado, nem usar este resultado para promover modelos ou alterar routing.

## Alteração proposta (laboratório, não produção)

A opção explícita Ollama envia `keep_alive` em segundos (inteiro 1–60).
Exige checkpoint, guarda de recursos e observador de residência. Antes do
primeiro pedido de cada sessão exige estado frio; antes dos seguintes, o
mesmo modelo residente. Se não confirmar o estado esperado, interrompe antes
de enviar o pedido e conserva o prefixo de resultados. Não faz preload,
não elimina modelos e não altera as guardas existentes. O chamador deve
usar o lease autorizado, verificar a identidade exacta e o estado real do
motor/recursos (incluindo a origem de /api/ps), e limpar apenas o modelo
experimental que carregou, com confirmação de estado. O observador deve
falhar fechado perante estado incerto. A residência declarada pelo motor
não prova que todo o modelo está na GPU.

O modo, TTL e sequência são verificados no checkpoint e na comparação.
Relatórios com configuração desigual, sequência inválida ou modo misto não
são comparáveis. A retoma preserva a precisão por caso, mas suprime a
comparação de latência entre sessões; o relatório legado não tem contrato
de residência verificado. Não misturar o checkpoint histórico parcial com
o protocolo novo. A TTL escolhida para a experiência é 30 s, não um novo
parâmetro de produção.

## Referência e regressões

Referência: `cee21232fbe35291792700d8872e837d69f3d120`.
O replay determinístico usa um servidor fictício que descarrega por omissão;
não usa rede, GPU, modelos nem o holdout real.

| Cenário sintético (24 casos) | Pedidos | Arranques frios observados | Resultado |
|---|---:|---:|---|
| Referência, sem TTL explícita | 24 | 24 | 24 guardados, 24 correctos |
| Candidato, servidor respeita TTL | 24 | 1 | 24 guardados, 24 correctos |
| Candidato, servidor ignora TTL | 1 | 1 | 1 guardado, adiado, sem score global |

Linux: 31/31 unitários na referência, 45/45 no candidato; replay acima
reproduzido. Ambiente suplementar isolado: os mesmos 31/31 e 45/45, replay
idêntico. Windows: fontes em staging com hashes iguais, execução de testes
adiada por indisponibilidade de lock (permission error 13), não forçada.
Mac não executou. Não é uma medição de latência real nem aprendizagem.

Reprodução em `labs/model-eval` (sem modelos):
```sh
python -m unittest -q
python replay_residency.py
```

O próximo ensaio real deve ter lease, pausa/recursos verificados, modelo e
motor fixados e observação de residência sob o mesmo lease. Comparar baseline
Qwen e candidato Llama no mesmo holdout, configurações e percurso; não
calcular ranking antes de cobertura integral. A alteração permanece
experimental, reversível, sem instalação em produção, alteração de gates,
treino, promoção, merge ou aumento de versão.
