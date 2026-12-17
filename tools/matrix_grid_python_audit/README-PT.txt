ORACLE MATRIX GRID - Auditoria Windows 1.2
Alternativa independente em Python 3.10+ sem PowerShell.
1. Descompacta para uma pasta local autorizada.
2. Executa Auditar-Windows.cmd.
3. Carrega 1 para Windows-01 ou 2 para Windows-02.
4. Envia apenas o ficheiro matrix-grid-Windows-*.json criado na mesma pasta.
Alternativa manual: py -3 windows_audit.py --node Windows-01
Nao requer administrador, pacotes adicionais, instalacao ou mudanca de
politicas de seguranca. Nao instala Tailscale; deteta apenas o cliente.
A auditoria e passiva: Windows via registo e Win32, CPU logica, memoria,
discos fixos, NVIDIA via nvidia-smi se encontrado em caminho conhecido,
ferramentas no PATH. Nao envia dados pela rede, nem inclui IP, nome real,
numeros de serie ou credenciais. Nao mede nucleos fisicos, carga de CPU,
VRAM nao-NVIDIA ou GPU nao-NVIDIA nesta alternativa: campos desconhecidos.
Os dados sao declaracoes de inventario, nao prova de autorizacao.
O validador 1.2 aceita tambem os relatórios anteriores, e o importador
continua offline. Validado com testes sinteticos no ambiente de
desenvolvimento; execucao no Windows real ainda pendente.
