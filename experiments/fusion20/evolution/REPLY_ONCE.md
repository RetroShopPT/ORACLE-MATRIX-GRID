# Morpheus · uma resposta HTTP por pedido

O ensaio isola o envio posterior à geração. Se o tratamento de erros incluir a escrita HTTP, uma ligação interrompida durante a resposta pode provocar uma segunda tentativa de envio com o código 503. O cliente pode já ter recebido os cabeçalhos ou parte do corpo. Não é possível corrigir uma resposta parcial acrescentando outro estado HTTP.

A candidata separa a produção e a serialização do envio. Uma falha de escrita, contagem ambígua ou falha ao descarregar o buffer termina a ligação sem repetir a operação. O resultado local `flushed` não garante a receção pelo cliente. Também foi possível receber toda a resposta antes de uma falha de descarga simulada.

## Âmbito

O adaptador destina-se a uma classe que herde primeiro de `SingleReplyMixin` e depois de `BaseHTTPRequestHandler`, com escrita binária síncrona sem buffer. O método POST chama `self.reply_once(produce)` uma única vez. A função devolve o objeto e o código HTTP antes da escrita. O exemplo admite apenas os códigos enumerados no módulo. O perfil é experimental e não abrange streaming nem outros servidores.

O cliente de teste verifica o tamanho em bytes e o JSON de uma única resposta. Para o ensaio de retoma, exige o texto sintético esperado e a mesma identidade de processo verificada antes e depois do pedido. A data de criação deve ser posterior à da instância anterior. Um PID reutilizado pode corresponder a outra instância. Estes dados são simulados e o chamador teria de verificar a associação ao processo real e fornecer um desafio novo. O ensaio não comprova a resolução de um pedido anterior nem permite libertar uma reserva.

## Reprodução

Na pasta deste documento, com Python 3.12, executar os dois comandos.

```sh
python3 -B -m unittest discover
python3 -B bench_reply_once.py
```

Em Python 3.12.16, os 87 testes de referência e os 10 novos passaram. O ensaio usa o mesmo processamento HTTP em memória, com uma reprodução sintética da ordem de tratamento de erros à data de `3621988`. Cruza quatro respostas com seis falhas de transporte. A geração é simulada. Cada pedido executa a função de produção uma vez.

| Métrica | Referência | Candidata |
|---|---:|---:|
| Tentativas de segundo estado HTTP | 6 | 0 |
| Retornos normais apesar de falha injetada | 14 | 0 |
| Falhas de envio com classificação própria | 0/24 | 24/24 |
| Controlos sem falha de envio | 4/4 | 4/4 |
| P50 em µs | 45,571 | 47,599 |
| P95 em µs | 56,203 | 62,178 |
| P99 em µs | 106,026 | 66,833 |

As categorias podem sobrepor-se. Os percentis medem o processamento no servidor em memória, sem inferência, em 100 pares de lotes de 30 pedidos normais após dez pares de aquecimento, com ordem alternada. P50 e P95 aumentaram. Uma medição de P99 não demonstra aceleração. Um teste adicional usou dois sockets locais sem abrir uma porta de rede. O cliente rejeitou os 216 cortes possíveis antes do último byte da resposta de controlo.

A referência normativa é a [RFC 9112, secções 6 e 8](https://www.rfc-editor.org/rfc/rfc9112.html#section-8). Foram usados [http.server](https://docs.python.org/3.12/library/http.server.html) e [http.client](https://docs.python.org/3.12/library/http.client.html). Os exemplos são originais e reservados a testes. Nenhuma alteração instalada. Para recuar, manter a classe anterior. Próximo passo após autorização e verificação de recursos e da reserva, validar a retoma no percurso real com um pedido sintético novo e medir separadamente geração e receção.
