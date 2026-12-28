# NEO — qualificar retoma de um journal existente

O wrapper experimental anterior bloqueia qualquer diretório de uma fonte
já existente. Isso é seguro, mas impossibilita retomar um prefixo legítimo
após interrupção. A nova função inspeciona exclusivamente a diretoria da
fonte, com a mesma identidade de snapshot e três pins independentes
(manifesto, número de recibos e tip). Verifica a sequência íntegra,
reconstrói o verificador incremental em memória e devolve um plano de
retoma, sem alterar ficheiros. Uma fonte completa é identificada como tal.

**Nunca** extrair o tip confiável da própria diretoria examinada: deve vir
de evidência externa de readback já persistida. Um recibo órfão após
interrupção, sem pin independente, bloqueia toda a retoma; nenhum
ficheiro é eliminado, ignorado, sobrescrito ou promovido. Falha perante
ausência, entrada inesperada, corrupção, symlinks/reparse points, alteração
durante leitura ou identidade errada. O chamador mantém os leases e
confirma as identidades; a proteção é para um ambiente cooperativo, não
uma sandbox contra escritores hostis. Limites: 8192 recibos, 1 MiB por
recibo, 32 MiB agregados. Nenhuma autorização de treino ou clearance.

## Teste sintético

- 67/67 regressões (16 novas), Python 3.12.16, Linux x86_64 isolado.
- 8 cenários de diretoria: referência 5/8; candidata 8/8. Os cinco
  casos inválidos continuam bloqueados. Retoma normal e manifesto vazio
  válido recuperáveis; fim já atingido identificado sem nova execução.
- Dois processos-filho terminados: um normalmente e outro com saída 17
  após persistir o terceiro recibo sem atualizar os pins independentes.
  A retoma normal produziu exatamente os bytes do terceiro recibo da
  execução ininterrupta; o órfão bloqueou. Hashes dos ficheiros inalterados.
- 120 pares alternados, conjunto de oito casos: P50/P95
  0,011775/0,013838 → 1,143549/3,073675 ms. Custo adicional de verificação
  comparado com a recusa imediata; não uma melhoria de latência.
- Sem validação em NTFS/Windows, ARM64, serviço ativo ou modelo.

`python -m unittest -q test_resume_directory test_incremental_journal test_overlap_coverage test_overlap_journal test_resumable_overlap test_numeric_overlap test_numeric_overlap_reference`

`python bench_resume_directory.py`

A integração no wrapper local é pendente e exige lease; não há alteração
automática ao coordenador, filas, fontes, modelos ou gates. A verificação
estrutural não confirma a validade semântica dos matches, proveniência,
separação global ou aprendizagem do modelo. Não é uma recuperação real
de uma máquina reiniciada.
