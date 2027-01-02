# NEO — diagnóstico da linhagem sem relaxar a avaliação independente

A mudança de geração do currículo pode produzir uma raiz fresca diferente
da última avaliação independente. Uma recusa do verificador estrito deve
continuar a impedir a admissão de um candidato, mas não precisa de impedir
o diagnóstico estrutural das exposições registadas.

A caminhada de ancestralidade mantém as verificações de identidade de
relatório e artefactos, diretórios, modelo, revisão, currículo, shards,
limite de profundidade, proveniência e ausência de replay de prática.
O verificador estrito conserva o estado e a recusa anteriores. O novo
diagnóstico devolve um estado explicitamente distinto, nunca a estrutura
admissível: uma raiz legada sem registo explícito continua a precisar
da âncora correspondente. Os APIs existentes de exclusão para avaliação
e de auditoria histórica estrita rejeitam o estado de diagnóstico.

A análise agregada usa um regenerador de splits com verificação de
fingerprints e mantém separados treino, validação e teste; aplica a
canonicalização ADD.B carry-only previamente verificada. Não devolve
prompts, respostas nem um holdout. Não prova ausência de pré-treino ou
de outras fontes de exposição, nem autoriza promoção.

## Resultado reproduzido

Python isolado Linux x86-64 e Python nativo Windows AMD64: 49/49 testes
aprovados em cada ambiente (39 regressões e 10 novos). Nos mesmos
artefactos locais experimentais:

| Métrica | Referência estrita | Candidata |
| --- | ---: | ---: |
| Âncora independente incompatível | Recusada | Recusada |
| Tempo da recusa estrita (uma observação Windows) | 144,97 ms | 141,12 ms |
| Gerações com diagnóstico de exposição | 0 | 10 |
| Apresentações verificadas de treino | 0 | 800 |
| Apresentações verificadas de validação/teste | 0 | 100/100 |
| Avaliação nova admitida | Não | Não |

O caminho diagnóstico completo demorou 194,89 ms (uma observação).
Sem alegar ganho de velocidade estatístico: o percurso é diferente,
o benefício é a visibilidade sem diminuir a segurança. Dos 800
exemplos apresentados em treino, 767 chaves projetadas únicas; no
split interno do último candidato, zero sobreposições projetadas de 10
validação e 10 teste contra o treino das dez gerações conhecidas.
Não é uma avaliação nova nem prova de independência global. Foram
observadas 100 classes ADD.B carry-only nos splits conhecidos, não
um inventário de todo o currículo. A busca limitada por nove recibos
históricos não encontrou uma âncora independente correspondente.

Próximo passo: localizar a âncora exata ou preparar uma avaliação nova
congelada, com exclusões de todas as fontes de exposição autorizadas
e critérios invariantes, antes de inferência sob lease. Nenhum modelo
foi carregado, treinado ou promovido; nenhuma alteração em produção.
