# Evidência de utilização de um ficheiro de lease (Windows, experimental)

Uma recusa de aquisição com errno 13 não distingue concorrência, ACL ou
outros problemas. A existência de um ficheiro de lock, a sua idade, o número
de ciclos adiados ou mesmo um PID não provam quem detém o byte-range lock.
Este diagnóstico complementa `lease_health.py`: consulta exclusivamente
um recurso de cada vez com Restart Manager, sem abrir o ficheiro para
locking, sem remover locks, sem parar processos e sem alterar gates.

Usa [RmGetList](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/nf-restartmanager-rmgetlist)
e [RM_PROCESS_INFO](https://learn.microsoft.com/en-us/windows/win32/api/restartmanager/ns-restartmanager-rm_process_info).
A identidade inclui PID **e** FILETIME de criação, novamente comparados
por GetProcessTimes com acesso QUERY_LIMITED_INFORMATION. Um PID reciclado
ou inacessível não é uma identidade verificada. Uma lista vazia não prova
disponibilidade; um utilizador confirmado do ficheiro não prova titularidade
do lock e não autoriza trabalho. Estado inconclusivo em erro, alteração
do ficheiro durante leitura, objetos inválidos ou limite de 128 identidades.
Não existe serviço, executor genérico ou integração com a produção.

## Comparação nativa, ambiente isolado

Python 3.12.16 Windows AMD64, ficheiro sintético de 17 bytes e um processo
filho por caso (fechado, aberto sem byte-range lock, aberto com byte-range
lock). A primeira versão da qualificação, que usava apenas o PID devolvido
por Popen para localizar o filho verificado, falhou nos dois casos abertos.
O runtime do venv tinha um launcher distinto do processo que abriu o
ficheiro. A candidata recebe o PID e FILETIME do processo de Python
efetivo através do marcador exclusivo da fixture e confirma a identidade
por API antes e depois da observação.

| Caso | Referência: correspondência PID launcher | Candidata: PID + FILETIME efetivo | ms ref / cand |
|---|---:|---:|---:|
| Fechado (zero utilizadores reportados) | correto | correto | 29,128 / 21,313 |
| Aberto, sem lock | 0/1 | 1/1 | 140,584 / 116,043 |
| Aberto, com lock | 0/1 | 1/1 | 122,385 / 110,244 |

Uma execução por braço, sem pretender melhoria estatística de latência.
No braço inicial e final, a API reportou um utilizador confirmado nos dois
casos abertos; apenas a correspondência com o filho conhecido estava
incorreta na primeira versão. A candidata identifica ambos, mas **não
distingue** ficheiro aberto de byte-range lock. Nenhum caso declara
ownership ou lease disponível; fixture inalterada. A primeira versão não
foi utilizada para observar recursos reais; a candidata foi posteriormente
usada em diagnóstico passivo local, cujos detalhes privados não são
publicados. Sem promoção, ganho de pesos ou latência de resposta.

12/12 testes portáveis Linux aprovados, 11/12 Windows e 1 skip intencional
(symlink sem exigir privilégios); 8/8 regressões do diagnóstico de leases
preexistente em Linux. A comparação nativa não substitui a aquisição
autorizada pelo mecanismo atual.

```sh
python -B -m unittest -q test_lease_resource_evidence test_lease_health
# Windows apenas, diretório temporário de staging dedicado:
python -B qualify_resource_evidence.py <diretorio-staging>
```

Rollback: não importar o módulo nem executar o script experimental. Nada
foi instalado em produção. A próxima decisão sobre atribuição de janelas
de treino/coordenação exige evidência de funcionamento e, se substancial,
aprovação; nunca inferir autorização por uma lista de recursos.
