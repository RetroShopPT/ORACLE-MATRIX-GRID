# ORACLE MATRIX GRID M2 — agente experimental Windows / coordenador
Estado: implementação e testes locais; ainda sem ligacao real entre computadores.
Python 3.10+ (biblioteca standard); Tailscale previamente autenticado. Não
instala serviços, não abre portas públicas, não altera definições de rede.
Não execute em máquinas de clientes sem autorização explícita.

## Trabalhos aceites (apenas sintéticos)
- hash_probe: cálculo de digest determinístico.
- compile_probe: compilação real de um pequeno ficheiro C fixo, não recebido
  da rede, por compilador selecionado localmente; não executa o binário.
- olie_dataset_probe: deduplicação e digest de três exemplos sintéticos.
Não efetua treino neuronal, inferência, compilação de projetos privados, ou
execução remota de comandos. O hash de compilação é resultado reportado,
não comprovação independente do compilador remoto.

## Antes de ligar os agentes
1. Confirmar relatórios, Python 3.10+ instalado e espaço/recursos.
2. Criar uma pasta privada fora do GitHub e Drive para guardar a base de dados,
   certificados e uma chave aleatória distinta de 32 bytes por nó. No Mac,
   use uma pasta com permissões 700 e ficheiros de segredos 600. As chaves
   devem ser transferidas por um canal privado aprovado, nunca pelo chat,
   email público, relatório de auditoria ou repositório.
3. Configurar ACL/grants da rede Tailscale para permitir apenas os nós
   autorizados e a porta TCP 9443 do Mac; não ativar exit node ou subnet router.
   Obter o IPv4 Tailscale localmente (100.64.0.0/10). Este intervalo por si só
   não demonstra pertença a uma rede Tailscale.
4. Gerar um certificado TLS privado contendo o IP Tailscale real do Mac
   no subjectAltName e distribuir apenas o certificado público (CA/certificado
   autoassinado) de forma autenticada. Verificar a impressão digital antes
   de confiar. Nunca enviar a chave privada TLS para os Windows.
5. O agente deve trabalhar com uma conta sem administrador e uma pasta local
   privada. Em Windows, restringir ACLs do ficheiro de chave à conta do agente.

### Exemplo de configuração (substituir todos os valores e caminhos)
No Mac, num diretório privado previamente criado:
```sh
umask 077
openssl rand -hex 32 > windows-01.key
openssl rand -hex 32 > windows-02.key
# Substituir MAC_TAILSCALE_IP pelo IP real autorizado
openssl req -x509 -newkey rsa:3072 -nodes -days 90 -subj '/CN=matrix-grid' \
  -addext 'subjectAltName=IP:MAC_TAILSCALE_IP' -keyout tls-key.pem -out tls-cert.pem
python3 grid_agent.py serve --db queue.db --bind MAC_TAILSCALE_IP \
  --cert tls-cert.pem --tls-key tls-key.pem \
  --node-key windows-01=windows-01.key --node-key windows-02=windows-02.key
```
Iniciar apenas quando houver autorização e espaço livre; para parar, Ctrl+C.
Não é iniciado automaticamente. Em outro terminal no mesmo diretório:
```sh
python3 grid_agent.py enqueue --db queue.db --node windows-01 --kind hash_probe
python3 grid_agent.py status --db queue.db
```
No Windows (PowerShell, com ficheiros colocados em pastas privadas e
caminhos reais; a chave de Windows-02 é diferente):
```powershell
py -3 grid_agent.py worker --server MAC_TAILSCALE_IP --node windows-01 --ca "C:\GridPrivate\tls-cert.pem" --key "C:\GridPrivate\windows-01.key" --work "C:\GridWork"
```
Para o teste de compilação, enfileirar compile_probe no Mac e acrescentar
`--compiler "C:\caminho\clang.exe"` no Windows. Para MSVC executar a partir
do Developer Command Prompt e usar o caminho absoluto para cl.exe.
O compilador deve ser escolhido pelo operador local, nunca pela rede.
Cada execução do worker reclama no máximo um trabalho e termina; basta
repetir manualmente. Sem execução em segundo plano ou serviço automático.
Se Python não existir, instalar a partir de canal aprovado antes de testar.

## Controlo e limitações
- HTTPS verifica certificado e endereço IP; pedidos HMAC por nó e nonces
  persistentes em SQLite, TTL de 90 s para o relógio e lease de 120 s.
- A fila aceita um trabalho ativo por nó; lease expirado fica em quarentena,
  sem repetir automaticamente. Limite de 256 trabalhos e 4096 nonces.
- Reserva estrita de 25 GiB para o coordenador e 25 GiB + 32 MiB para a pasta
  de trabalho do agente; agente exige pelo menos 2 GiB de RAM disponível.
- O ensaio C tem timeout de 20 s e artefacto limitado a 1 MiB; o ensaio não
  é sandbox de execução geral. Ainda não coordena carga CPU/GPU/temperatura
  com outros projetos; por isso não ativar trabalho automático/persistente.
- Estado TLS, enrolment, revogação, recuperação, compilação Windows e ML
  devem ser validados nos dispositivos reais. O certificado e as chaves
  expiram/rodam manualmente; revogar um nó requer parar o servidor e
  retirar a chave da configuração antes de reiniciar.
- A prova digest_verified apenas confirma resultados determinísticos
  sintéticos; não constitui prova de hardware ou execução física remota.
- Não enviar código privado nem gerar custos. Nada é enviado ao GitHub
  ou Drive pelo agente.

## Validação
`python3 -m unittest -v test_grid_agent.py`
Os testes usam dados sintéticos e TLS loopback temporário; compilador local
real quando disponível. As exceções de gate nos testes são injetadas em
funções dentro do processo de teste, não são opções da CLI de produção.
