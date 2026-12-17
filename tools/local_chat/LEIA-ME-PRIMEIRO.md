# ORACLE Studio + MATRIX GRID — Ubuntu
## Instalação recomendada (depois de instalar Ubuntu)
Abre a pasta do pacote no terminal. Confirma que estás no computador Ubuntu e tens Internet:
```bash
bash install-ubuntu.sh
```
O instalador valida os ficheiros, verifica espaço (25 GiB + margem), instala dependências oficiais e Tailscale, instala os dois Studios na conta do utilizador e faz auditoria local. O sudo poderá pedir a tua palavra-passe e o Tailscale irá pedir autenticação na tua conta. Não há chaves pré-instaladas. Se já estiver ligado, preserva a sessão existente.
Ubuntu Server: `bash install-ubuntu.sh --server`. Sem Internet (dependências já presentes): `bash install-ubuntu.sh --offline`. Instalar Tailscale sem iniciar sessão: `bash install-ubuntu.sh --no-connect`.
## Primeiro arranque
- ORACLE Studio Chat: prepara a pesquisa RAG; configura um llama-cli e GGUF locais de origem confiável para experimentar geração limitada. Não descarrega modelos.
- MATRIX GRID Studio: verifica CPU, RAM, disco, GPU, drivers, ferramentas e Tailscale. Não confunde Tailscale ligado com nó MATRIX GRID inscrito.
- Antes de ativar o agente, é preciso validar localmente a CA, a chave individual e a configuração do coordenador Mac. Ver documentação do agente no checkout. Não transferir a chave pelo GitHub ou Drive.
## Segurança
Sem formatação da pen, sem partições, sem acesso remoto público, sem código privado, sem serviços do ORACLE em segundo plano, sem modelos nem treino automático. Tailscale é o único serviço de rede instalado pelo modo online; regras da rede e autorização são mantidas pelo administrador. Não é uma validação real de GPU ou de execução distribuída.

## Instalador gráfico (Ubuntu Desktop)
O ficheiro .deb **ORACLE Setup Studio** pode ser aberto no instalador de pacotes do Ubuntu, quando disponível. Alternativa: `sudo apt install ./ORACLE-Setup-Studio-Ubuntu-v0.1.5-alpha.deb`. Depois, abre ORACLE Setup Studio no menu. A instalação online abre um terminal para sudo e autenticação Tailscale; verifica o resultado nesse terminal. Para Ubuntu Server, usa o script CLI do pacote portátil: `bash install-ubuntu.sh --server`. Não precisas do .deb no servidor.
