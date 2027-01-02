# Qualificação de referência conjunta NEO68K / OLIE — trace NOP

Evidência do ensaio em 22-12-2026; hipótese única: a referência
Musashi sem trace explicitamente ativo mascara exceções de trace.
Ver [PR Faithful #15](https://github.com/RetroShopPT/AmigaRecompKit/pull/15),
commit `eb7b764843997355d2bad045cd2967c56654fd77`. Não houve alteração de runtime ou promoção.

| Mesmo witness | Baseline OFF | Candidato ON |
|---|---:|---:|
| Musashi (todos) | 512/1024 | 1024/1024 |
| Musashi (T=1) | 0/512 | 512/512 |
| Moira (todos) | 1024/1024 | 1024/1024 |
| MOVE.B (cada referência) | 8192/8192 | 8192/8192 |

As revisões fixadas, comandos e âmbito constam do commit Faithful.
O resultado é uma qualificação de referência independente, não
precisão do modelo, qualidade integral do Faithful, nem latência
Morpheus. A consulta técnica ao snapshot anterior recuperou
conhecimento de MOVE.B mas não respondeu ao novo problema trace
(classificação: incompleta; não avalia pesos do modelo).

Validador de regressões das contagens `qualify_trace.py`: exige
exatamente os dois grupos por modo, o controlo negativo T=1 OFF,
T=0 intacto, a fronteira intermédia Moira e MOVE.B. Em Linux, Windows
e macOS, 10/10 testes cada e qualificação dos mesmos quatro ficheiros
de resultados com hashes iguais. A execução C++ foi apenas em Linux;
nas outras máquinas só se validou o resultado e o código Python.
Não foram jobs realmente expedidos pelo scheduler GRID, nem
repetir exemplos em três máquinas os torna novos.

Reproduzir com resultados do witness da PR #15:
```sh
python3 -m unittest -q test_qualify_trace
python3 qualify_trace.py /path/to/isolated/results
```
O diretório contém off-result.txt, on-result.txt,
off-move-result.txt e on-move-result.txt; cada execução deve
terminar com código 0, guardar o stdout e a revisão/configuração.
Este parser verifica contagens esperadas, não autentica a geração
do stdout; não substitui execução dos witnesses.

SHA-256:
- qualify_trace.py: 101cadbd6bacf9d9b4809af28f87e7bc3a2b152420043c0af0d83467ce424e4a
- test_qualify_trace.py: 6a45a19ab3177ac95968227891ed3df3ded1cbcd9e196c640d2f924608f6ce7b
- off-result.txt: 6f99265054f080fb80df746c6bcb98fce0b0430831ef943040ebcebb8361035a
- on-result.txt: cb75f795584922ee51e1711ab8bb9eea5d415ae9c7790c7a1652e2d33d8d8fe2
- off/on-move-result.txt (cada): 77837a457befdd19c66c5c217cdfd710282712a5147210dc62841aef4fa0f4ff

1024 estados exclusivos de avaliação; 8192 casos de regressão já
conhecidos, não admitidos ao treino. Aprendizagem estruturada:
distinguir o T inicial de SR ativo e SR empilhado, o PC guardado
da entrada no handler e a fronteira arquitetural do número de
chamadas de uma API de emulação. Não extrapolar para IRQ ou trace
de outras instruções. Próximo teste Faithful: IRQ mascarada e
elegível sem trace, condicionado ao estado dos serviços e leases.
