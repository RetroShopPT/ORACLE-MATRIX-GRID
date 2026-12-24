# SenseNova: contrato experimental de respostas choice

**Estado:** validação offline, não integração NEBU, não inferência nem
autorização de ações. O especialista não fica disponível por este teste.

Hipótese: a validação de forma do smoke test oficial, suficiente para verificar
exemplos, não é uma fronteira de confiança para decisões provenientes de um
modelo. No percurso CLI, a leitura JSON normal aceita chaves duplicadas e
`check_answer` verifica o intervalo da confiança mas não a sua fórmula.
O código nativo calcula a confiança como o excesso normalizado da probabilidade
máxima relativamente à uniforme; **não é uma probabilidade calibrada de acerto**.

Referência fixada:
- [SenseNova-Decision 757d60d89cd1759679ca64eee1ab281520644e58](https://github.com/OpenSenseNova/SenseNova-Decision/tree/757d60d89cd1759679ca64eee1ab281520644e58)
- [tests/smoke.py](https://github.com/OpenSenseNova/SenseNova-Decision/blob/757d60d89cd1759679ca64eee1ab281520644e58/tests/smoke.py) — blob Git `831dbd82e2f5578af0f72358cc66c1ddb98770bc`; SHA-256 `6273999dbfc8c02d32f274f19711aba4186eb65a9f8cd506a784adb362d538a8`.
- [server-decision.cpp](https://github.com/OpenSenseNova/SenseNova-Decision/blob/757d60d89cd1759679ca64eee1ab281520644e58/src/llama.cpp/tools/server/server-decision.cpp#L948-L957), [CLI envelope](https://github.com/OpenSenseNova/SenseNova-Decision/blob/757d60d89cd1759679ca64eee1ab281520644e58/src/llama.cpp/tools/server/sensenova-decision-infer.cpp#L544-L545).

A implementação aceita exclusivamente uma pergunta choice nativa com 2–32 IDs
predefinidos pelo chamador, respostas UTF-8 até 16 KiB, envelope e campos
exatos, distribuição finita sem booleanos e soma unitária, máximo coerente e
confiança recalculada com tolerância absoluta de 1e-5. Não admite JSON com
chaves repetidas nem campos de ação arbitrários. Empates continuam válidos
como evidência, mas a seleção simulada abstém-se. Os pisos de confiança e
margem são parâmetros explícitos de experiência; não são política nem um
critério validado de promoção. Uma resposta consistente e errada continua
possível, como demonstra o teste.

## Reproduzir

Python 3.11+ sem dependências. Obter separadamente o ficheiro upstream indicado
e confirmar o hash; o benchmark repete essa validação antes de importar o
módulo. Nenhuma chamada de rede, modelo, runtime ou execução de ações.

```sh
python -B -m unittest -v
python -B bench_choice_contract.py --upstream /path/to/pinned/tests/smoke.py
```

No ambiente independente x86_64/Python 3.12.16: 7 grupos unittest aprovados;
37 casos sintéticos distintos (7 válidos, 30 inválidos), exclusivamente de
avaliação. O percurso de referência é a leitura JSON, verificação de IDs e
tokens de entrada e função oficial check_answer do smoke CLI, isoladas da
inferência e do acerto semântico. Resultado 23/37 classificações esperadas,
14 falsos aceites; candidato 37/37, nenhum falso aceite ou rejeição de caso
válido neste conjunto. P50 amortizado por resposta 14,184→14,919 µs;
P95 80,135→78,238 µs (200 lotes alternados; ambiente partilhado, incluindo casos
de JSON longo/profundo, não latência do Morpheus nem do modelo). O custo de
validação mediano aumentou aproximadamente 5,2%; não se afirma aceleração.
A redução de falsos aceites é de contrato, não melhoria da precisão do modelo.

Próximo passo: depois de validar o binário e a inferência Q4+projetor real,
recolher respostas públicas/sintéticas, testar compatibilidade e calibrar
abstenção num conjunto independente. A avaliação oficial de visão/box, score,
noul, temporal e o despacho GRID continuam por realizar. Não instalar este
módulo em produção nem alterar routing, modelos, gates ou serviços. Rollback
experimental: descartar a branch; não há migração ou estado externo.
