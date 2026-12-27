# Ensaio real base-only do terminador de chat (experimental)

## Hipótese e percurso

Depois de qualificar a template real (PR #63), comparar, **na mesma instância
base** Qwen2.5-Coder-1.5B-Instruct, o EOS legado 151643 com o conjunto
experimental [151643, 151645]. O tokenizer e o modelo foram carregados
localmente e sem rede; metadata verificada contra hashes pinados. O ficheiro
de pesos teve tamanho e mtime verificados antes/depois, não SHA-256 completo
neste ensaio. NF4 double quant FP16, greedy, limite 16 tokens, dois batches de
quatro controlos sintéticos de cópia de literais em cada braço, ordem alternada
após warmup. Não houve adaptador, treino, holdout anterior nem alteração de
produção. Ambos os leases foram adquiridos; a carga experimental terminou.

O avaliador é o código publicado nos PRs #59–#63, em particular
`terminal_control_pairs.py` / `keyed_pairs.py` / `paired_run.py`.
Os tickets são associados à posição do input no batch antes da geração; não
constituem prova contra um produtor que associe deliberadamente tokens
incorretos. O teste verifica correspondência exata de prefixo até ao marcador.

## Resultado

| Métrica | EOS legado | EOS experimental |
| --- | ---: | ---: |
| Respostas corretas e completas | 0/8 | 8/8 |
| Incompletas pelo contrato estrito | 8/8 | 0/8 |
| EOS de chat dentro do payload | 8 | 0 |
| EOS de chat como terminal | 0 | 8 |
| Tokens contados na saída | 56 | 40 |
| Latência batch P50 (ms) | 1972,306 | 1547,580 |
| Latência batch P95 (ms) | 2093,630 | 1580,076 |
| Primeiro passo de decode batch P50 (ms) | 360,982 | 353,549 |
| Primeiro passo de decode batch P95 (ms) | 435,180 | 356,125 |
| Tokens/s agregados | 13,773 | 12,789 |

**8/8 transições de prefixo exato, 0 divergências.** No baseline, o marcador
de chat aparece dentro da resposta e o EOS legado encerra posteriormente;
no candidato, o mesmo prefixo chega ao marcador e termina aí. Este é um
defeito de política de terminação de geração demonstrado nestes controlos.
O P50 do tempo batch caiu 21,53% e o P95 24,53%; são apenas dois batches por
braço, não estimativas robustas de percentis nem TTFT do cliente. Existe uma
redução do número de tokens e também dos tokens/s; não se trata de um
aumento de throughput do motor. Carregamento do modelo 7844,652 ms,
percurso emparelhado 19,339 s; pico de memória PyTorch 1 679 822 336 bytes
alocados e 2 531 262 464 reservados. A leitura independente confirmou o
resultado e o processo experimental terminou.

77/77 testes unitários de regressão da cadeia executados em ambiente
independente; os oito módulos usados no ensaio foram comparados byte a byte
com o commit pai do PR. Os testes nativos desta execução são os oito
controlos reais acima, não uma afirmação de 77 testes nativos.

## Limites e próximo passo

Não é um ganho de pesos nem uma medição de precisão geral do modelo;
são controlos simples, novos, sem tradução, programação ou aritmética.
Não prova o efeito num candidato adaptado, nem no percurso até ao utilizador.
Manter a remediação pendente; qualificar a alteração no conjunto independente,
congelado e disjunto por competências, com controles de regressão,
sem voltar a treinar answer-only ou promover o modelo. Uma mudança de
política de produção exige evidências comparáveis e decisão autorizada.

O JSON adjunto contém apenas medidas sanitizadas e identidade pública do
modelo; não é a reprodução de um log privado, não contém prompts, tokens
gerados, caminhos, conversas, credenciais, configurações ou datasets privados.
