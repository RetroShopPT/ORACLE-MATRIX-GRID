# Inscrição do worker Linux — piloto M2

## Âmbito

Um único coordenador existente no Windows; o Linux só consulta e executa os tipos fixos de probes suportados por `matrix_grid_m2.py`. A alteração não cria um segundo ciclo de aprendizagem, não executa comandos arbitrários e não promove modelos. O ficheiro `ENABLE_LINUX_01` é opt-in; cada nó possui HMAC e pin de certificado próprios. Ausência ou duplicação de identidade impede o arranque. O worker verifica a presença de `PAUSE_WORKER`, usa lock não bloqueante, grava estado atomicamente e faz uma consulta limitada por execução.

## Reprodução

Estes ficheiros destinam-se a revisão e integração no runtime M2 existente (não são um instalador autónomo). No Windows, colocar a cópia experimental de `grid_host.py` e os testes junto de `matrix_grid_m2.py`, com runtime e dependências existentes; executar `python -B -m unittest -v test_grid_enrollment`. Não copiar chaves ou certificados para o Git. No Linux, colocar `poll_worker.py` junto do módulo M2 compatível e das credenciais locais emitidas para o nó. O coordenador tem de estar acessível pelo transporte privado autorizado; a descoberta exige um único peer Windows online. Verificar os certificados com OpenSSL em modo estrito, incluindo CA keyUsage, Subject Key Identifier, Authority Key Identifier, finalidade e SAN do servidor. Não desativar validação TLS.

A unidade de utilizador systemd deve executar uma consulta de cada vez com `Type=oneshot`, `Nice=10`, `CPUQuota=100%`, `MemoryMax=512M`; temporizador `OnBootSec=30s` e `OnUnitInactiveSec=25s`. Usar diretório de trabalho e interpretador absoluto adequados, credenciais privadas e `loginctl enable-linger` apenas se autorizado. O exemplo é uma configuração de referência; não inclui os caminhos nem a configuração privada reais.

## Evidência — 21-12-2026

| Verificação | Referência | Candidato |
|---|---|---|
| Mesmo percurso de autenticação privada Linux → Windows | TLS rejeitado pelo Python estrito: AKI ausente; CA sem keyUsage | mTLS e HMAC aceites sem alterar as exigências TLS |
| Testes de inscrição/supervisão | não aplicável | 9/9 no Windows |
| Probe de hash distribuído | indisponível antes da inscrição | recebido e digest verificado no coordenador |
| Probe de compilação distribuído | indisponível antes da inscrição | compilação bem-sucedida, 323 ms de execução reportada pelo worker (digest não verificado independentemente) |
| Heartbeat | sem inscrição | ready=1, consultas periódicas bem-sucedidas |
| Arranque Linux | pendente | timer enabled/active, serviço success, linger=yes; reinício real não ensaiado |

A referência e o candidato usam o mesmo coordenador e percurso TLS. Não existe latência de inferência comparável, melhoria de precisão ou treino concluído demonstrados nesta intervenção. O Windows continua com tarefas agendadas em modo Interactive, o que limita a disponibilidade após um arranque sem início de sessão. O certificado anterior e o supervisor anterior foram preservados localmente para rollback; não incluir backups de chaves, endpoints ou ficheiros de configuração no repositório. Para reverter, pausar o worker, aguardar ausência de leases e usar o mecanismo existente de exclusão do coordenador antes de restaurar a cópia verificada. Não remover locks nem reiniciar máquinas.
