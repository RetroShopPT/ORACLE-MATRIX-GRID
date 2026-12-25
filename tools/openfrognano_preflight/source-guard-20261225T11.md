# 25-12-2026 — proteção de snapshot Windows do OpenFrogNano

A tentativa de iniciar uma nova investigação de dependências parou na regressão prévia `change_after_file`: 77/78 testes, com uma falha no verificador de inputs existente. Não foram efetuadas consultas de metadados para o lock alternativo, downloads de wheels/pesos, instalação ou inferência. A hipótese deste ciclo passou a ser corrigir a corrida no snapshot antes de qualquer conversão.

## Resultado reproduzível

CPython 3.12.16 Windows AMD64, NTFS, 12 ficheiros sintéticos de 131 072 bytes cada; ordens A/B/B/A, 24 casos válidos e 32 mutações por implementação. A mutação altera bytes de um ficheiro já verificado, conserva o tamanho e restaura mtime.

| Percurso | Referência | Candidato |
|---|---:|---:|
| Aceitação dos casos válidos | 24/24 | 24/24 |
| Rejeição das mutações | 0/32 | 32/32 |
| Aceitações de conteúdo alterado | 32 | 0 |
| Decisões corretas | 24/56 | 56/56 |

O resultado decorre da manutenção de handles Win32 durante todo o snapshot, com partilha de leitura mas sem partilha de escrita/eliminação. O diretório é protegido de renomeação/eliminação durante o scan. Aberturas incompatíveis e mapas com acesso de escrita são rejeitados pelo sistema operativo; referência oficial: https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew . Conservam-se hashes, identidade, membros, regras de reparse/hardlink, verificação do gate e unwind dos handles. A primeira candidata falhou no caso de subconjunto (FileNotFoundError em vez de rejeição explícita); corrigida com verificação de membros antes da abertura e repetida a regressão.

Windows: 76/76 testes em staging (1,161 s); depois de instalar apenas os dois ficheiros no perfil experimental com backup validado: 76/76 (1,230 s). Linux independente (não LINUX-01): ambos 56/56 neste benchmark; o novo mecanismo é Windows-only. Em Linux mantém-se a verificação de identidade e hash e é necessário assegurar exclusão cooperativa de escritores. O guarda não dá garantia após fecho do contexto; futura conversão deve manter a exclusão até consumir os inputs, sob lease autorizado. Não há demonstração de resistência a um adversário privilegiado.

P50/P95 de casos válidos por ronda estão no JSON anexo. Os valores sintéticos não provam aceleração geral, latência MORPHEUS nem custo de hashing de pesos reais. Sem mudança em produção, treino, promoção, cadência, gates ou reinício. SenseNova permanece rejeitado; o lock pinado do OpenFrogNano permanece bloqueado pela verificação de dependências/licenças anterior. Próximo passo: retomar investigação de dependências separada apenas por metadados, confirmar compatibilidade e não executar conversor sem clearance, lease e smoke sintético.

Reprodução: fornecer uma cópia preservada de `source_bytes.py` anterior (PR head 3ee5147fa94dc1ab0497e4d036082dd06e64ab36) e o candidato; executar `benchmark_source_guard.py BASE CANDIDATE TEMP_DIR RESULT.json` com diretório temporário isolado. O ficheiro de resultados é criado exclusivamente. Os dados são sintéticos e não constituem dataset de treino nem benchmark de modelos.
