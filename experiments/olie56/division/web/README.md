# OLIE 5.6 — integração DIVU/DIVS no serviço de chat Web

Depende da PR #18 e do módulo local oracle-fusion/oracle_routing_v1/olie_div.py. A extensão reutiliza a regra lá validada. A alteração aplica-se ao gateway Windows existente, preservando a autenticação e os percursos anteriores para outros pedidos.

## Âmbito
Apenas pedidos explícitos suportados pelo módulo de divisão, num novo chat com uma mensagem do utilizador, ou precedida exclusivamente pela política de idioma do modelo Morpheus que foi revista e aprovada localmente. Histórico, políticas diferentes, pedidos demasiado curtos em orçamento de tokens (<128), modo Mac, modelo especialista e divisão por zero seguem o percurso anterior. Não desativa a verificação de identidade nem abre uma nova porta permanente. O ficheiro de hash de política é configuração local, não deve ser publicado.

## Preparação
Colocar os quatro módulos Python nesta pasta de preparação: oracle-fusion/div-review dentro da instalação Windows. Rever a política de sistema atual do modelo ORACLE FUSION AUTO (no caso testado, apenas preferências de idioma PT-PT). Criar localmente olie-div-web-policy.sha256 com o SHA256 em ASCII do texto de política UTF-8 após strip(). Não aprovar políticas com instruções incompatíveis com uma resposta direta. Executar test_web.py com o venv do Grid. Executar install_web.py apenas se passar. O instalador compara os hashes do teste e guarda oracle_auto_gateway.pre-div-web. A extensão fica disponível no próximo arranque do gateway, sem reiniciar o serviço neste procedimento. A operação rollback de install_web.py restaura o gateway anterior no disco se não tiver havido edições concorrentes. OLIE_DIV_OFF no diretório do módulo de divisão desativa ambas as vias.

## Evidência — 20/12/2026
Pergunta sintética: No 68000, como ficam as flags do CCR em caso de overflow na DIVU.W?
Gateway existente, loopback /v1/chat/completions, streaming, um pedido: primeiro texto 11.981 s, total 16.862 s, resposta incorreta. Candidata: mesmo protocolo, instância temporária no Windows, sem inferência e sem exposição externa, 11 pedidos com streaming e 11 sem streaming. Medianas de dez pedidos streaming após excluir o primeiro: TTFT 1.85 ms, total 2.09 ms. Alternam contexto vazio e política local aprovada. Respostas completas verificadas nos 22 pedidos. Autoteste original do gateway PASS. A comparação é indicativa, não uma medição controlada da latência total do iPhone. O serviço atual continua em execução com o código carregado anteriormente. Confirmação em produção e interface Web após arranque normal pendente. Nenhum modelo ou peso alterado.

Registos web-test.json e ficheiro de hash são locais. Não os publicar. Guardar as evidências na auditoria diária.