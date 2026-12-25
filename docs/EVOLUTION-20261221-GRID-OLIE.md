# ORACLE / MATRIX GRID — evidência consolidada de 21-12-2026

Estado observado às 14:14 (Lisboa) e complementado pela reprodução independente
do benchmark e publicação documental. Este é um índice de candidatos, ensaios e
limites, não uma release nem uma aprovação de merge. OLIE 6.0 e MORPHEUS 2.0
continuam designações de desenvolvimento.

## Repositórios e resultados

| Projeto | PR / revisão | Evidência | Estado |
|---|---|---|---|
| MATRIX GRID Linux | [#23](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/23), `99efe6c2` | 512 casos sintéticos em native/QEMU ARM64/QEMU M68K; 9/9 testes de inscrição; hash autenticado e compilação de 323 ms; timer e linger configurados | Worker inscrito; reinício real não ensaiado |
| GRID × NEO68K | [#24](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/24), `1668eb4d` | F2.46 rejeita primeiro caso; F2.47 1024/1024 passos e 192/192 guardas no Linux; 7/7 testes do verificador e 9 blobs verificados | Execução direta isolada, não distribuição automática Faithful |
| GRID ARM64 | [#25](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/25), `70f17ebf` | 60 000/60 000 resultados contra C; 59 998 prompts únicos; 198,682 ms → 136,151 ms, 1,459× em Linux-01; pedido autenticado real concluído em 756 ms de execução, digest verificado | Sonda fixa diária em produção, não treino nem execução nativa ARM64 |
| NEO68K Faithful F2.47 | [AmigaRecompKit #10](https://github.com/RetroShopPT/AmigaRecompKit/pull/10), `e85d8bd2` | CTest 4/4 por configuração Windows (incluindo ASan/UBSan); reprodução Linux acima acrescentada à documentação | Candidato, runtime e XTREME inalterados neste update documental |
| ORACLE FUSION 2.0 | [#20](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/20), `4b85191b` | 6 testes, 32 lookups singulares vs 4 únicos preservando 32 respostas (24 respondidas, 8 não resolvidas) | Lote sintético; não é comparação de latência de conversa |
| OLIE/MORPHEUS divisão | [#18](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/18), [#19](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/19), [#21](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/21) | 2552 casos por referência em #18; #19 candidato isolado 22/22, mediana TTFT streaming quente 1,853 ms (n=10), referência live única 11,981 s incorreta; #21 zero divisor 0/24→24/24, 50/50 não-zero inalterados | Percursos restritos; sem ganho geral de modelo e sem confirmar ativação live de #19 nesta auditoria |
| OLIE diagnósticos | [#22](https://github.com/RetroShopPT/ORACLE-MATRIX-GRID/pull/22), `2c596122` | Cinco testes novos e sete existentes passaram; candidato de diagnóstico agregado instalado reversivelmente anteriormente | Não altera scores ou gates; avaliação posterior continua necessária |

Os resultados históricos de cada PR estão identificados como tal. Neste update,
o script original do benchmark ARM64 foi recuperado e publicado na PR #25:
blob `b4d192bb9005bec3972b013a91e1c986bcdad84d`. Reexecução num ambiente
independente: 60 000/60 000, 4 controlos negativos rejeitados, 4/4 testes unitários,
142,840 ms → 115,479 ms (1,237×). Estas medições não são da mesma máquina e não
substituem as do Linux-01. Não foram gerados dados para treino.

## Estado real dos nós e supervisão

- Windows: coordenador existente, tarefa local com último resultado 0. Último
  ciclo observado às 14:12: relatório NATS com 11 tarefas, dois clientes, uma
  recuperação, uma duplicação tardia rejeitada, zero pendentes. Não é uma prova
  de recuperação após reinício ou independência da sessão do Windows.
- Linux: timer worker ativo e habilitado, heartbeat observado; validação
  independente Faithful e sonda ARM64 distribuída demonstradas.
- Mac: ligado à corrente, 31 GiB livres (97% ocupado); sem carga adicional.
  A cópia main do repositório, tal como a do Linux, estava limpa.
- O diretório de execução Windows não é um checkout Git, pelo que não é possível
  afirmar sincronização integral de todos os ficheiros locais. Não fazer upload
  global da árvore (contém artefactos, configurações e dados privados).

## Aprendizagem, remediação e dados

- 80 relatórios observados pelo último audit; ferramenta de referência
  ARM64 30/30 e M68K 30/30, dois lotes de prática de 30 linhas cada, mantidos.
- Seis pedidos de remediação pendentes: M68K v42_project_traces, v44_m68k,
  v46_ccr, v47_blocks; ARM64 v45_translate e v47_blocks. Não declarar resolvidos
  por teste determinístico de ferramenta ou pela repetição diária da sonda.
- Corpus readiness: quatro revisões públicas, 10 hashes, 693 701 linhas;
  29 623 instruções coincidentes entre Magicoder e CodeFeedback (PR #23).
  Dados brutos continuam em quarentena. A curadoria posterior e verificação de
  licenças/proveniência e separação treino/validação/teste não foram comprovadas
  como concluídas nesta auditoria; não publicar/admitir datasets ou métricas
  de aprendizagem não validadas.
- Sem treino ou promoção novos por este update; ferramentas verificadas não
  equivalem a melhoria dos pesos de um modelo.

## Próximos passos verificáveis

1. Finalizar a curadoria deduplicada com licenças, proveniência e holdout
   independente; admitir apenas após evidência documentada.
2. Executar avaliação nova, congelada, de v47 ARM64 e traces M68K, com
   modelo-only versus assistido, sem repetir candidato rejeitado.
3. Preparar um tipo de tarefa Faithful por manifesto fixo, separado de
   comandos arbitrários, com lease, timeout, provenance e saída verificável;
   validar falhas e rollback antes de ativar no coordenador existente.
4. Verificar recuperação de serviços após reinício real apenas com autorização;
   conservar prioridade da inferência e serviços de escritório.

Todos os candidatos permanecem em branches e PRs; nenhum merge, versão,
modelo ou configuração de produção foi alterado por esta atualização. A
documentação e fontes sintéticas publicadas não incluem conversas, credenciais,
documentos comerciais, logs privados nem datasets proprietários.

## Seguimento: feedback técnico verificado ao Oracle (21/12/2026)

- [AmigaRecompKit PR #11](https://github.com/RetroShopPT/AmigaRecompKit/pull/11),
  commit `f895f1b080d1583ed1e09fd1c7d1c7d96864628c`: extensão DBcc com 49 152
  comparações diferenciais e 147 456 guards no Linux, regressão BRA aprovada.
- O Oracle tinha devolvido uma resposta incompleta. A correção foi validada
  independentemente e importada pelo mecanismo existente de conhecimento revisto
  (cinco factos técnicos vinculados ao commit). Não foi criada outra fila.
- Antes: zero factos recuperados no percurso de consulta explícita do projeto.
  Depois: cinco factos recuperados no mesmo percurso, referência ao commit
  confirmada. Total de factos revistos no ledger: 6 → 11; anteriores preservados.
- Ensaio numa cópia SQLite consistente antes de aplicar: reimportação acrescenta
  zero duplicados; commit incorreto e consulta sem relação recuperam zero;
  consulta nova sobre contador expirado recupera a evidência dos 14 ciclos
  nominais. O endpoint local confirmou também que a revisão F2.47 anterior
  não recebe inadvertidamente os factos do candidato DBcc.
- A cópia de segurança e o registo de auditoria mantêm-se locais. Não se
  publicam a base de dados, as conversas ou os prompts privados.
- Supervisão: fechar o circuito erro → correção validada → memória técnica
  deduplicada → teste de recuperação → avaliação independente. Não confundir
  recuperação de conhecimento com generalização ou melhoria dos pesos;
  nenhum treino, promoção, nova versão ou novo ciclo de coordenação.

## Seguimento: NEO68K CTest e feedback Oracle em Windows (21/12/2026)

- [AmigaRecompKit PR #11](https://github.com/RetroShopPT/AmigaRecompKit/pull/11)
  agora em `f5e9dc5f8d4ef0c193f99e66220758a5bc6c5f52`. Integração CTest opt-in
  (commit `d253d16f37b486bf21be001a60058f188bfb988a`) consultada com Context7;
  quatro testes C por omissão, quatro witnesses diferenciais adicionais quando
  autorizados e com referências presentes. Configurações inválidas rejeitadas.
- WINDOWS-01, controlo negativo F2.47 6/8, candidato 8/8 OFF e 8/8 ON. Cada
  configuração repete os mesmos 49 152 DBcc + 147 456 guards (Moira regular e
  precisa) e 1 024 BRA + 192 guards. Não somar como casos únicos. 41 blobs fonte
  verificados; referências pré-compiladas reutilizadas, não recompiladas.
  O runner local inicial precisou de corrigir uma asserção de formato do
  resumo CTest; os logs reais confirmam exit 0 do candidato OFF e ON.
- Oracle recuperou conhecimento DBcc previamente revisto; após esta validação,
  mais três factos associados ao novo commit (11 → 14 no ledger, zero
  duplicados, factos anteriores preservados). O mesmo percurso de consulta
  explícita passou de sem evidência a recuperar 6/8 e 8/8 com commit correto.
  Esta é recuperação validada de memória, não generalização dos pesos.
- Sem novo treino, promoção, versão ou alteração de produção do NEO68K.
  Não houve ganho de velocidade demonstrado. Próximos testes: limites de
  deslocamento ímpar, trace/IRQ e ARM64 nativo, uma hipótese por ciclo.

## Seguimento: DBcc, deslocamentos ímpares, 21/12/2026

- [AmigaRecompKit PR #12](https://github.com/RetroShopPT/AmigaRecompKit/pull/12)
  em `fe1064131c4eb399620fabe60e0a4debdeb1b4c2`, empilhada sobre #11: permitir
  deslocamento ímpar só se condição verdadeira, sem alterar AOT/XTREME. O caso
  falso, mesmo contador expirado, permanece uma recusa conservadora, não uma
  exceção Address Error implementada. A referência Moira C68000 verifica o
  alinhamento antes de decidir pelo contador no caminho falso; requer nova
  qualificação de referência com suporte de erro de endereço e frame/prefetch.
- Linux default/ON/UBSan parcial e Windows CTest OFF/ON aprovados. No Windows,
  referência anterior 6/8 e candidato 8/8, ambas as variantes Moira. 24 576
  casos novos de três vias, 24 576 recusas deliberadas intactas e 122 880
  guards adicionais; os 49 152 casos pares e 1 024 BRA anteriores passaram.
  As matrizes repetidas não contam como novos casos únicos. Sem comprovação
  de ganhos de velocidade (controlo negativo termina cedo), ciclos de bus ou
  ARM64 nativo. Execução direta, isolada e sequencial nos dois nós, não job
  despachado pelo coordenador GRID.
- Coordenador local às 14:52: deferred / lock_unavailable, próximo retry sem
  interromper worker; NATS status pass, zero pendentes. Não remover o lock,
  não inferir treino, não duplicar ciclo. Linux worker timer ativo observado.
- Oracle recuperou os resultados #11 da memória revista. Na #12, consulta
  antes sem evidência; após três factos revistos, recuperação com commit e
  contagens corretos. Ledger 14 → 17, zero duplicados e anteriores preservados,
  cópia SQLite local. Não é aprendizagem de pesos, nem treino ou promoção.
- Próxima hipótese: qualificar separadamente Address Error e prefetch do caso
  falso antes de trace/IRQ/ARM64. Não usar os testes de recusa como prova de
  conformidade de exceção física.

## Seguimento: qualificação de Address Error DBcc (21/12/2026)

- [AmigaRecompKit PR #13](https://github.com/RetroShopPT/AmigaRecompKit/pull/13), draft sobre #12, `b5353a41e7dc673ee1d82563dd2f1a11ab26b51b`. Testemunha C++ e verificador Python em Linux x86_64 com referências fixadas. 96 configurações DBcc únicas, 144/144 comparações de controlo por configuração OFF e ON, 2 casos MOVE.W de dados ímpares (4 observações por build).
- Com Address Error ativo, Moira vetor 3 no primeiro passo 24/24 (contador zero 8/8, não zero 16/16); Musashi 0/24 no primeiro passo, 16/16 no segundo passo só nos não expirados, com Dn e PC empilhado diferentes. Os controlos de dados passam a gerar vetor 3 de 0/4 para 4/4. Referências discordam; não alterar Faithful, XTREME ou versões. Próxima prova: testemunho independente de barramento ou CPU real. Sem comparação de velocidade ou precisão do modelo.
- Oracle: recuperação dos factos #12 confirmada; consulta #13 antes insuficiente, depois recuperação dos três factos revistos, com SHA exato; ledger 17 → 20, ensaio isolado, backup consistente, deduplicação e testes de commit incorreto/consulta sem correspondência. Não é aprendizagem de pesos. Não admitir estas testemunhas de teste ao treino.
- Hora UTC fechada 14–15: Windows 18 relatórios / 720 optimizer updates (hora anterior: 20 / 800), 1440 apresentações de treino, 0 candidatos aceites, 0 adapters gravados, 0 promovidos. Não agregar precisão entre splits diferentes. Coordenador: 8 practice_checked, 4 adiados por lock; 12 reports NATS na hora, último pass, 15 jobs, 0 pendentes, 1 recuperação, 1 duplicado tardio rejeitado. Sem reenfileirar, remover lock ou sobrepor coordenadores. Catálogo federado observado depois da hora, 42 entradas; não inferir novo corpus admitido.
- Linux: ensaio direto isolado, compilação serial nice, não despachado por NATS; Mac ligado à corrente mas não utilizado devido à carga existente. Sem teste novo no Windows da semântica de Address Error, sem dados de TTFT/P50/P95 comparáveis nesta hora. Fila de treino/remediação inalterada; a prova é de referências, não resolve reclamações de qualidade dos candidatos.
