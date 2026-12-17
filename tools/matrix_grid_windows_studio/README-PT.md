# MATRIX GRID Windows Studio — 0.1 experimental
1. Instalar Python 3.10+ com Tcl/Tk se ainda não estiver instalado.
2. Extrair o ZIP e abrir Start-Matrix-Grid.cmd. Não necessita PowerShell,
   administrador, nem alteração de ExecutionPolicy.
3. Separador Auditoria: escolher o nó e guardar um JSON novo. Não envia dados.
4. Separador Agente: indicar o IPv4 Tailscale aprovado do Mac, escolher CA
   pública, chave privada do nó e pasta de trabalho. O compilador é opcional.
   Só inicia um trabalho sintético após confirmação; requer configuração e
   autenticação prévias do servidor. Não inclui chaves ou credenciais.
5. O agente não instala serviços nem executa comandos arbitrários.
   Não faz treino neuronal ou compilações de projetos reais nesta fase.
6. Aplicação experimental: testada a lógica, ainda sem execução visual Windows.
