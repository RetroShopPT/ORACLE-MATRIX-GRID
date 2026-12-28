# NEO — persistir pins de readback por checkpoint

A qualificação de retoma do PR #74 exige manifesto, contagem e tip de uma
fonte independente. O scanner experimental anterior só guardava os pins
no recibo agregado depois de concluir a execução. Uma interrupção antes
desse recibo tornava a retoma legitimamente impossível, mesmo quando o
último checkpoint já tinha sido validado e relido.

A extensão guarda, após cada checkpoint verificado, uma pequena prova
externa: número, identidade da execução, hash do manifesto e da fonte,
tip e hash da prova anterior. A prova é publicada sem substituição com o
helper de publicação exclusiva do PR #46. A retoma revalida o prefixo
por inteiro, usando uma diretoria de evidência separada e explicitamente
confiada pelo chamador. A identidade da execução e o manifesto são pins
externos do plano; nunca se escolhe a autoridade ou o tip pelo conteúdo
da diretoria de journal. Se um chunk existir sem prova, continua bloqueado.
Não há eliminação de provas, chunks órfãos ou aliases pendentes.

Isto protege a retoma cooperativa após interrupção, não uma transação
atómica entre vários ficheiros, uma falha de energia, ou um atacante com
acesso de escrita à diretoria de autoridade. A publicação requer
hard-links e mantém os leases existentes; o código não os adquire.
O chamador deve fornecer o tip verificado **antes** do próximo chunk.
Uma falha de publicação deixa o checkpoint como órfão; não o adotar.

## Comparação reproduzível, apenas sintética

Python 3.12.16 Linux x86_64 isolado. O baseline emprega PR #74 com o pin
agregado, ou o prefixo vazio conhecido pelo plano, sem inventar pins.
A candidata acrescenta a evidência por checkpoint:

- 9 processos-filho terminados com código 17 nos limites de publicação.
- 6/9 → 9/9 estados corretamente identificados; três situações legítimas
  recuperáveis sem recibo agregado (pin 1, pin 2, fonte completa).
- Os dois cenários de chunk órfão e o cenário de corrupção permanecem
  bloqueados; bytes da continuação idênticos à execução ininterrupta.
  Hashes dos ficheiros inalterados durante a leitura/retoma.
- 100 pares alternados, conjunto de nove leituras P50/P95:
  1,352742/2,860590 → 4,056217/8,660965 ms.
- 25 pares alternados, publicação de três chunks e agregado, P50/P95:
  3,365635/4,572176 → 5,735009/8,824490 ms.
- 96/96 regressões (20 novas, 67 anteriores, 9 do helper PR #46).

Custo adicional de verificação e publicação; não melhoria de latência.
A requalificação integral por checkpoint pode repetir trabalho, pelo que
a integração futura deve medir o custo perante o verificador incremental
já validado, sem saltar validações.

`PYTHONPATH=.:result_publication python -m unittest -q test_checkpoint_pins test_resume_directory test_incremental_journal test_overlap_coverage test_overlap_journal test_resumable_overlap test_numeric_overlap test_numeric_overlap_reference result_publication.test_publication`

`python bench_checkpoint_pins.py`

Sem teste NTFS/Windows neste ciclo, nem alterações ao scanner ativo,
fila, política de retenção, produção, modelos ou gates. Não prova
clearance, qualidade dos matches, melhoria do Morpheus ou aprendizagem.
