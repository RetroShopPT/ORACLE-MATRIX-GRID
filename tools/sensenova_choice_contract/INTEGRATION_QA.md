# NEBU: SenseNova, integração experimental local (24/12/2026)

Esta proposta depende do contrato de escolha do PR #41 e do binário validado
no PR #40. Não cria serviço, coordenador, job GRID ou alteração de modelo
estável. O código de integração é genérico: o operador fornece os caminhos de
perfil e flag; a configuração e a cópia de segurança locais não são publicadas.

## Âmbito

- O entry point `handle(question, root, profile, flag)` devolve None para
  qualquer pedido normal. A ponte existente só chama este entry point para
  `/senseqa` seguido de um de três IDs fixos: `red-left`, `red-middle`,
  `red-right`. Não aceita caminhos, imagens, prompts externos, shell ou ações.
- As imagens PNG são geradas sinteticamente pelo código. O baseline independente
  percorre os píxeis e calcula a posição do objeto vermelho. O resultado de
  SenseNova só é selecionado se o JSON estrito, confiança, margem e comparação
  independente forem aprovados; senão é devolvido o resultado determinístico.
  Os limiares experimentais 0,20 e 0,10 não são calibração de precisão.
- O perfil fica disabled por omissão; a flag estrita exige
  `{"schema":1,"enabled":true,"scope":"synthetic_qa_only"}`.
  O manifesto do operador fixa os três ficheiros por identidade, tamanho,
  SHA-256 e mtime. A verificação completa dos pesos foi repetida localmente
  antes do staging; por chamada verifica-se a identidade, metadados e hash
  do executável. O caller não fornece caminhos.
- O native runner usa o mecanismo existente de prioridade/worker lock, as
  verificações de pausa e motores idle, RAM >= 10 GiB, VRAM livre >= 6000 MiB,
  utilização <= 10% e temperatura < 68 C, com limite 2048 tokens, timeout e
  processo de baixa prioridade. O hint não bloqueante não substitui o lease.
  Nenhum lock é removido ou contornado. A execução nativa não aciona o GRID
  scheduler. O allowlist atual de jobs GRID não inclui inferência SenseNova;
  não se alteram os gates/servidores existentes sem validação e aprovação.

## Evidências

- 22 grupos unittest (7 contrato anterior + 15 integração) aprovados no
  ambiente independente; 15/15 novos grupos também no Windows.
- Manifesto Q4, projetor e binário integralmente revalidados, sem download.
- Referência real primeira tentativa no percurso de staging, mesmo fixture
  red-left: lease ocupado, fallback determinístico correto em 3373,160 ms.
  Candidato com hint não bloqueante: lease ocupado, fallback correto em
  24,942 ms (um par de observações, ~99,26% menor; não é P50/P95 de modelo).
  Sem execução nativa nesses dois ensaios, sem alegação de precisão/velocidade
  do modelo. O input SHA-256 é idêntico em ambos:
  `811cd4e77ec335b6644c4b7ff8a3739b846b4b29dac0fb3b53a450e6ffbabfae`.
- Ligação local na ponte per-call: flag **desativada**. Teste por invocação
  MCP existente: pedido normal snapshot exatamente igual antes/depois;
  pedido QA red-left regressou pelo fallback em 18,075 ms (tempo do handler,
  não do transporte); caminho não autorizado rejeitado. Backup integral do
  ficheiro anterior validado por SHA-256 e substituição atómica; nenhum restart.
  A alteração local é limitada ao prefixo explícito, não ao routing normal.
- A primeira inferência visual oficial anterior (PR #40) passou com IoU 0,969793
  e 7,265 s. Não prova os novos casos sintéticos ou integração nativa.

## Validação e rollback

`python -B -m unittest -v` neste diretório. A ativação real requer o lease
autorizado e os casos novos executados, saída JSON validada, exemplos oficiais,
repetições comparáveis e verificação end-to-end da seleção e fallback.
Não promover modelos; não modificar o scheduler ativo. A desativação é a
flag com enabled false; o rollback do hook restaura atomicamente a cópia
exata do bridge apenas se a identidade do ficheiro instalado ainda coincidir.
O fallback e a flag desativada não constituem disponibilidade do modelo
no GRID.

A observação limitada posterior (7 amostras durante 35 s) não encontrou
safe point: última amostra 1149 MiB livres, lease indisponível. Nenhum
modelo foi carregado nesse ensaio; mantém-se a flag desativada.
