# MORPHEUS · Confirmação de resposta após recuperação

Ensaio isolado de 30/12/2026, a partir de `2c5a50888da400bbc33d8fab0d367c094a2e92f4`.
O controlo `verified_probe` exigia igualdade com um objeto de dois campos.
Aplicado ao perfil completo do chat, esse critério exclui respostas válidas e
aceita a forma abreviada sem identificação do modelo. O controlo continua
disponível para o seu formato original.

O ensaio exige que o chamador verifique a identidade do processo antes e
depois da transação. Só admite uma instância mais recente do que a anterior.
Cada objeto emite um desafio novo e consome a primeira tentativa de confirmação,
mesmo se falhar. Valida o modelo esperado, a função de programação e a resposta
exata. Um modelo pode falhar a cópia do desafio mesmo com o serviço disponível.
Um resultado negativo exige diagnóstico.

O perfil é deliberadamente restrito ao emissor HTTP/1.0 do ensaio com JSON
UTF-8, captura completa até 8192 bytes e corpo até 4096 bytes. Aceita uma duração
entre 0 e 3600 segundos e uma contagem de 1 a 64 tokens, valores escolhidos para
este teste. Rejeita campos extra, chaves repetidas e enquadramento ambíguo.
Não substitui um cliente HTTP geral. Não comprova libertação de recursos,
identidade real do servidor, qualidade do modelo ou recuperação do serviço.

## Reprodução

Na pasta deste documento, executar `python -B -m unittest discover` e
`python -B bench_chat_probe.py`. A referência passou 97 testes e a candidata
103, sem falhas, em Python 3.12.16. O mesmo emissor produziu os mesmos 43
casos sintéticos para os dois validadores. Os casos são apenas de avaliação.

| Medida | Referência | Candidata |
|---|---:|---:|
| Respostas completas aceites | 0/12 | 12/12 |
| Falsas aceitações | 1/31 | 0/31 |
| P50 por lote (ms) | 2,008 | 0,389 |
| P95 por lote (ms) | 4,490 | 0,714 |
| P99 por lote (ms) | 5,540 | 1,712 |

Medição de 100 pares com ordem alternada após 10 pares de aquecimento.
Inclui a classificação das capturas com o desafio fixado. Exclui a criação de
pedidos, recolha de identidades, rede e inferência. A primeira implementação
com duas passagens aumentou a mediana e foi descartada.

Um teste separado criou 16 pares de sockets no mesmo processo, com desafios
novos, emissor de eco e leitura até ao fim. As 16 primeiras confirmações
passaram e as 16 repetições foram rejeitadas. Entre 32 tentativas concorrentes
para o mesmo objeto, apenas uma confirmou. Nenhum acesso a modelos ou serviços.
O próximo passo é validar o perfil no percurso real quando autorizado e livre.
Para reverter basta deixar de usar os novos ficheiros de laboratório.

Referências técnicas
[JSON em Python](https://docs.python.org/3.12/library/json.html#repeated-names-within-an-object)
e [enquadramento de mensagens HTTP](https://www.rfc-editor.org/rfc/rfc9112.html#section-6.3).
