# Extração offline — 25/12/2026

**Hipótese:** no percurso anterior de retoma, ZIPs completos eram verificados em `resume_download` e novamente em `run` antes de extrair. A mesma validação pode ocorrer numa única passagem de SHA-256, conservando o descritor aberto e verificando o gate antes de cada leitura de verificação. A rotina local não descarrega ficheiros e não substitui runtime existente.

| Comparação no mesmo conjunto de ZIPs sintéticos | Referência (`run`) | Candidato (`run_local`) |
|---|---:|---:|
| Bytes entregues à verificação integral | 10 464 | 5 232 |
| Ficheiros extraídos byte a byte idênticos | 2/2 | 2/2 |

Redução de 50% nos bytes de verificação (não nos bytes totais de I/O, nem na latência de inferência). 20/20 grupos aprovados no Python independente (0,043 s) e Windows (0,307 s). Inclui corrupção, falta de ZIP, colisão, perda de gate durante SHA, preservação do lock de terceiros e do runtime existente. Sem pedidos de rede na rotina offline.

**Ensaio Windows real:** 780 986 837 bytes de ZIPs completos permanecem preservados; o candidato voltou a verificar ambos antes da extração. Gate disponível em duas amostras sucessivas; 16,44 s após a primeira amostra, lock do worker novamente ocupado, ainda com 7 112 MiB VRAM livres e utilização GPU 1%. A tentativa terminou de forma conservadora (deferred, runtime não publicado), 18,71 s de execução do processo. O perfil mantém os ZIPs completos, não se descarregaram de novo. O primeiro lançamento pelo intérprete das ferramentas falhou antes do ensaio (ausência de psutil); retomado com o intérprete Oracle já instalado, sem alterar dependências.

**Limite:** a menor verificação não resolve, por si só, a duração da extração transacional sob janelas curtas. Não houve execução CUDA, instalação de pesos, qualidade do modelo ou promoção. Próximo passo: conceber e testar staging incremental de entradas com checkpoints verificáveis, validação integral dos ZIPs, propriedade exclusiva e publicação atómica, sem relaxar gates ou reter locks do worker para impedir trabalho interativo. Evitar repetir a mesma extração integral sem uma hipótese nova. Em alternativa, concluir a extração se o gate já oferecer uma janela suficientemente longa. Não alterar cadência ou modelos em produção.
