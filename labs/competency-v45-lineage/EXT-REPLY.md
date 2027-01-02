# NEO V45 · Diagnóstico de respostas EXT.L e SXTH

Uma resposta pode devolver o identificador certo e falhar o cálculo. O
chamador valida o transporte, a conclusão, o papel e o modelo. Depois
passa a `classify` o D0 original, um identificador sintético e a resposta
em memória. O identificador permite correlacionar pedidos e respostas.
Não serve de autenticação. O módulo não guarda os argumentos.

O contrato exige RX seguido de seis dígitos hexadecimais maiúsculos,
um espaço e oito dígitos hexadecimais maiúsculos. Aplicamos `strip()`
como na comparação de referência. Limitamos a entrada a 512 caracteres
antes dessa operação. Só `exact` conta como acerto.

| Exemplo com D0 igual a 0x45678006 | Resultado | Interpretação |
| --- | --- | --- |
| RXABCDEF FFFF8006 | exact | Destino correto |
| RXABCDEF FFFF80 | format | Sem valor completo no formato exigido |
| RX012345 FFFF8006 | challenge | Outro identificador |
| RXABCDEF FFFF8007 | low | Pelo menos um dos 16 bits inferiores difere |
| RXABCDEF 00008006 | upper | Só há diferenças na metade superior |

Uma alteração nas duas metades recebe `low`. Estas categorias descrevem a
saída. Não permitem deduzir o raciocínio interno. Se o formato falhar, a
causa numérica fica por determinar. Para traços explícitos usar `ext_trace`.

## Comparação de 30/12/2026

Na mesma sequência de 63 respostas sintéticas, a igualdade estrita aceitou
7 e rejeitou 56. O diagnóstico manteve as 63 decisões e distinguiu 28 erros
de formato, 7 de identificador, 7 na metade inferior e 14 apenas na superior.
A referência binária deixava os 56 motivos indeterminados. Os 51 testes
passaram, incluindo os 47 anteriores. A referência C11 coincidiu com o
cálculo Python nas 65 536 palavras. Não houve treino ou medição do modelo
nesta comparação.

Com Python 3.12.16 em ambiente isolado, por lote de 63 respostas, P50/P95
de 38,333/86,059 µs para igualdade estrita e 67,789/214,652 µs com diagnóstico.
São 31 rondas alternadas com médias de 100 lotes por ronda. O diagnóstico
opcional tem custo adicional. Os tempos excluem rede, carregamento e inferência.

```sh
python3 -B -m unittest discover
cc -std=c11 -O2 -Wall -Wextra -Werror ext_reference.c -o reference
python3 -B bench_ext_reply.py ./reference
```

Uso isolado e facultativo. Excluir estes exemplos de treino e de avaliação
de modelos. Sem alteração do router, das condições de aceitação ou do vigilante.
