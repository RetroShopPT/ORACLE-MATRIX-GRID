# Arranque do motor e avisos de descoberta da GPU

O tempo total de arranque não indica onde se acumulou um atraso. Para uma janela isolada, a função `phases` separa dois intervalos observados no registo. O primeiro começa quando o servidor anuncia o arranque e termina quando comunica que está a carregar o modelo. O segundo termina na primeira indicação de prontidão. Um aviso de descoberta da GPU é um instante. A sua posição no registo não revela quando a descoberta começou ou quanto tempo bloqueou um pedido.

## Entrada

Só usar com um único arranque identificado, o mesmo processo, um relógio estável e correlação verificada com uma resposta concluída. Abster-se se houver concorrência ambígua, falhas de recolha, inversões ou empates. Não ordenar para esconder erros. O chamador normaliza as linhas localmente. Nunca exportar comandos, ambiente, caminhos, pedidos ou respostas.

Para a revisão [Ollama v0.40.23](https://github.com/ollama/ollama/blob/v0.40.23/llm/llama_server.go#L1458-L1472), usar os eventos seguintes em ordem estrita. Cada linha contém o instante relativo em ms, uma etiqueta e um inteiro. Usar zero no último campo salvo indicação em contrário.

- `start` para o anúncio de arranque na linha 494.
- `waiting_error` opcional para o estado transitório de erro antes do carregamento. Não equivale ao código HTTP final.
- `loading` para a mudança para o estado de carregamento na linha 1459.
- `ready` para a primeira indicação na linha 1471 e, se existir, a segunda do mesmo arranque. Converter a duração apresentada em segundos para ms. A origem interna na linha 1114 difere do anúncio inicial. A função reutiliza as verificações de `startup_ms`.
- `gpu_timeout` para cada [aviso de descoberta](https://github.com/ollama/ollama/blob/v0.40.23/discover/runner.go#L584) dentro da janela, inclusive antes do arranque e depois da prontidão.
- `chat` como último evento, com o código HTTP 200 observado no fim do pedido.

Limite de 64 linhas. O resultado contém duração comunicada, dois intervalos observados e contagens de avisos antes, durante e depois do arranque. O valor nulo indica evidência insuficiente. Não somar a duração comunicada aos intervalos. Não interpretar os intervalos como tempo exclusivo de leitura, tempo até ao primeiro token ou prova de causalidade.

## Verificação

Executar `python -B bench_startup_phases.py` e `python -B -m unittest -q`. As 576 janelas sintéticas são construídas a partir de durações e posições conhecidas. A projeção anterior e a nova análise acertaram as 576 durações iniciais. Só a nova análise fornece a separação dos intervalos e dos avisos, correta nas 576 janelas. Trata-se de cobertura de diagnóstico. Não houve alteração de latência, modelo, política ou serviço nesta experiência.
