ORACLE / MATRIX GRID - NODE AUDIT 1.1.0
====================================
Inventario portatil e local para Windows e Ubuntu. A auditoria nao contacta
a rede, nao modifica configuracoes e nao requer administrador. A instalacao
opcional do Tailscale e uma operacao separada com confirmacao e UAC.

WINDOWS SERVER / WINDOWS DESKTOP
1. Extrai a pasta ZIP para um local de trabalho autorizado.
2. Abre MatrixGrid-Audit.cmd.
3. Escreve Windows-01 ou Windows-02 (alias, nao o hostname).
4. Clica Auditar maquina. Revê o relatorio e escolhe Guardar relatorio JSON.
5. Se o Tailscale ja estiver instalado, nao sera reinstalado nem alterado.
6. Se faltar, clica Instalar Tailscale e confirma. O instalador oficial
   completo 1.106.6, publicado no canal estavel em 17/12/2026, e descarregado
   por HTTPS apenas de pkgs.tailscale.com. A assinatura Authenticode deve
   ser valida e o editor Tailscale Inc.; caso contrario, cancela.
7. Termina a instalacao oficial e escolhe Log in no Tailscale (icone junto
   ao relogio). Entra na mesma rede privada que o MacBook Pro, apenas com
   autorizacao do proprietario/administrador. Nao partilhes chaves.
8. Clica Verificar Tailscale. Running indica estado local, nao comprova
   conectividade com o Mac nem autorizacao para executar tarefas.
9. Envia o JSON ao chat ORACLE. Repete na outra maquina.
   O estado do Tailscale e apresentado sem IP, hostname ou identidade.

Para instalar em modo de linha de comandos (com interface do instalador):
  powershell.exe -NoProfile -File .\MatrixGrid-Audit.ps1 -NoGui -NodeLabel Windows-01 -InstallTailscale
A auditoria e guardada antes da instalacao. Se ja instalado, a conta e
preservada. Caso contrario, confirma SIM quando solicitado.
Em Server Core, a interface grafica do instalador pode nao estar disponivel:
usa as instrucoes MSI oficiais e a autenticacao CLI conforme a politica local.
https://tailscale.com/docs/install/windows/msi
Nao altera firewall, DNS, regras da rede, rotas ou exit nodes diretamente.
O instalador oficial cria o servico e adaptador de rede do Tailscale.
Para tarefas remotas, sera preciso configurar permissoes e agentes MATRIX GRID.


Se a politica PowerShell impedir o script, nao contornes as regras da
organizacao. Pede ao administrador para rever/autorizar o script.
Se a politica permitir, remove apenas a marca de download do ficheiro
depois de verificar a sua origem (Propriedades > Desbloquear).
Em Windows Server Core, usa PowerShell 5.1 ou posterior:
  powershell.exe -NoProfile -File .\MatrixGrid-Audit.ps1 -NoGui -NodeLabel Windows-01
Nao requer alteracao permanente de ExecutionPolicy.

UBUNTU DESKTOP / SERVER
Python 3 normalmente ja esta instalado; nao sao necessarias bibliotecas
externas. No terminal da pasta extraida:
  python3 matrix_grid_audit_linux.py --node Linux-01
Envia o JSON criado. Depois de reinstalar/migrar para Ubuntu Server,
executa novamente o inventario. Nao sao instalados drivers ou pacotes.

O RELATORIO
CPU (arquitetura, modelo, nucleos, carga instantanea), memoria, discos fixos
ou sistemas de ficheiros locais (capacidade livre, sem nomes de volumes),
GPU e VRAM NVIDIA se nvidia-smi estiver disponivel; ferramentas detetadas
no PATH. "false" em tools_on_path nao implica que a ferramenta nao esteja
instalada; pode nao estar no PATH. VRAM nao-NVIDIA fica desconhecida.
Nao inclui hostname, IP, MAC, numeros de serie, chaves, utilizadores,
processos, caminhos privados, ficheiros pessoais ou passwords.
A auditoria nao efetua benchmarks, teste de CUDA ou inscricao na rede MATRIX GRID.
A disponibilidade real para tarefas precisa de testes e autorizacao laterais.
Relatorios de capacidade nao sao prova de que uma maquina esta autorizada.

VALIDACAO
O coletor Linux foi testado no ambiente de desenvolvimento, nao no Ubuntu
do utilizador. O coletor Windows e a instalacao Tailscale precisam de validacao num Windows real.
A instalacao nao foi executada neste ambiente de desenvolvimento.
O validador Python valida o formato e imprime apenas um resumo; nao liga
ao servidor e nao converte o relatorio em autorizacao remota.
  python3 validate_report.py matrix-grid-Windows-01-YYYYMMDD-HHMMSS.json
