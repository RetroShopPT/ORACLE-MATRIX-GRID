# Diagnóstico experimental de capacidade disjunta: extração M68K

29 de dezembro de 2026 — sem seleção/admissão de holdout ou treino.

Hipótese: fixar um banco de referência e contar, no segundo banco, grupos
de identidade efetiva que não colidem com o primeiro. A identidade conserva
posição, largura e valor extraído; bits exteriores ao campo não criam um novo
caso semântico. Respostas distintas ou iguais por si só não definem identidade.
O diagnóstico falha perante uma etiqueta ou gramática de extração inválida,
ignora explicitamente outras famílias e devolve apenas contagens agregadas,
nunca operandos nem atribuições de exemplos a splits.

## Comparação local dos mesmos bancos fixados

| Medida | Referência sem filtro | Diagnóstico de grupos exclusivos |
|---|---:|---:|
| Linhas de extração no banco candidato | 500 | 54 |
| Grupos distintos no banco candidato | 160 | 30 |
| Grupos comuns ao banco de referência (147 grupos) | 130 | 0 |
| Linhas do candidato com chave comum | 446 | 0 |
| Linhas para além da primeira por grupo exclusivo | — | 24 |

446/500 (89,2%) das linhas candidatas colidem com o primeiro banco.
Os 30 grupos exclusivos têm todos largura de 1–4 bits; existem zero grupos
exclusivos de largura 5–8, 9–16 e 17–32. Assim, aumentar a quantidade de linhas
não resolve a cobertura de competências. Mesmo 24 casos escolhidos destes
grupos não constituiriam um holdout representativo de toda a extração de
32 bits. O filtro não cria uma partição material nem autoriza qualquer avaliação;
a exposição real de treino e a colisão com os restantes corpora não estão provadas.
As famílias legadas ainda não reconhecidas continuam a impedir clearance geral.

A referência independente C bit a bit confirmou as 1000 etiquetas da família,
sem divergências. O terceiro corpus fixado não continha linhas desta família.
91/91 testes (10 novos, 81 regressões) passaram tanto em Windows como em Linux
isolado. Sem GPU, treino, promoção ou alterações em produção. Medição do
diagnóstico em Windows, 7 pares alternados: P50 8,568 ms (contagem de colisões)
e 13,795 ms (diagnóstico completo, mais contagens e verificações), não é
uma melhoria de latência nem uma medição de inferência. O resultado é uma
restrição de capacidade observada, não aprendizagem do modelo.

Próximo passo: preparar, exclusivamente em staging, um conjunto de referência
sintético de extração com cobertura por largura e posição, provenance verificável
e auditoria de todas as fontes de treino relevantes; validar com C independente.
Enquanto a disjunção não estiver demonstrada, não admitir um lote nem modificar
a política de aprendizagem.
