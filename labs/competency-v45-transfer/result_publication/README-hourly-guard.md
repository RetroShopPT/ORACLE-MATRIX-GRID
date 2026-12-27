# Recuperação de horas fechadas — cancelamento cooperativo (experimental)

O chamador anterior verificava pausa/recursos/prazo antes e depois do scan, mas o scan podia fazer uma travessia completa entre essas verificações. Uma pausa durante a leitura deixava todos os reports ser lidos antes de devolver o controlo; nenhum resultado parcial era publicado. Esta experiência acrescenta apenas o callback opt-in `guard` aos dois caminhos de leitura, mantendo a política, contadores, identidade de ficheiros, limites, verificação de diretórios e formato de resultado existentes. O chamador continua responsável pelos leases e pelo estado dos recursos. O callback deve levantar uma exceção para parar (não devolver False); o leitor devolve apenas `ScanError("guard_stopped")`, sem detalhes privados. O chamador pode preservar uma causa sanitizada no seu próprio estado. A ausência de callback mantém o percurso funcional anterior.

Verificações antes de I/O, durante ambas as enumerações, antes da entrada e após leitura de um report, antes da agregação e antes do retorno. O scan não interrompe I/O síncrono, parsing ou outras operações já iniciadas, e não promete prazo absoluto. O callback deve ser barato; amostrar CPU/temperatura ou atividade interativa conforme orçamento, não fazer consultas caras em cada entrada. Sem alterações a políticas/produção, agendamento, modelo, gates ou leases.

## Referência e medição

Pai: PR #59, commit abfadc0ecf77e41d17cde7eaf686ed26fb72657a. O benchmark fixa os dois módulos por SHA-256 e usa a mesma fixture de 1024 reports sintéticos (três horas pedidas, 192 reports selecionados), mesmas opções de scores e repetição, valida resultados completos e hashes contra a fixture. Ambiente isolado x86_64/Python 3.12.16; não é nó GRID. Dois ensaios alternados, 15 e 25 rondas por braço. Pausa simulada ao terminar a terceira leitura.

| Percurso (ms) | Pai P50 / P95 | Candidato P50 / P95 |
|---|---:|---:|
| Normal, 15 | 88,642 / 105,868 | 85,989 / 216,468 |
| Pausa, 15 | 83,444 / 162,265 | 0,976 / 1,950 |
| Normal, 25 | 96,795 / 203,757 | 90,693 / 137,558 |
| Pausa, 25 | 93,809 / 136,800 | 1,191 / 1,606 |

Em ambos os ensaios, o número de leituras até à recusa passou de 1024 para 3 (99,71% menos). Sem recusa, os resultados integrais e contadores são iguais e lêem-se os mesmos 1024 reports. P95 normal instável (uma regressão observada no primeiro ensaio, não reproduzida no segundo); não há conclusão de aceleração normal. 125 testes aprovados, 1 ignorado por requerer Windows nativo (126 executados/selecionados, 6 novos). Incluem recusa antes de leitura, durante a travessia e no último checkpoint, caminho de uma hora e de múltiplas horas, não divulgação de detalhes, preservação de erros de formato e nenhuma mudança nos originais. A execução privada no Windows continua indisponível por recusa de lease; não houve reconstrução real, ganho de inferência ou aprendizagem. Não integrar automaticamente. Próxima validação: percurso isolado nativo sob lease autorizado, callback barato e retirada imediata se o P95 normal regredir de modo reproduzível. Rollback: desligar callback ou manter commit pai; nenhum estado persistente é modificado pelo leitor.
