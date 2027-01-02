# OLIE V45 — auditoria de equivalência e linhagem ARM64

22-12-2026 — hipótese única: a auditoria de sobreposição de operandos anterior
não reconhece os formatos específicos de tradução V45. A mesma pergunta de
seleção de uma instrução pode variar os números, CPU e ordem das opções
sem testar uma nova competência.

Experiência de leitura isolada: candidato experimental continuous-000902,
Qwen2.5-Coder-1.5B-Instruct, avaliação v45_translate. O teste interno
subiu de 3/10 para 4/10; não é avaliação independente.
Regenerados quatro lotes de 80/10/10 e verificados hashes de banco,
lote, IDs dos splits, relatórios e artefactos conhecidos. As etiquetas
dos 400 exemplos foram verificadas contra a tabela de tradução e cálculo
unsigned de 32 bits independente da função geradora. Apenas agregados:

| Mesmo percurso de auditoria | Anterior | Novo |
| --- | ---: | ---: |
| Reconhecimento das 320 linhas de treino conhecido | 0/320 | 320/320 |
| Reconhecimento do teste do candidato | 0/10 | 10/10 |
| Reconhecimento da validação do candidato | 0/10 | 10/10 |
| Seleção: estrutura equivalente no teste | não detetável | 7/7 |
| Seleção: menu na mesma ordem no teste | não detetável | 4/7 |
| Execução: operandos efetivos coincidentes no teste | não detetável | 0/3 |

Validação: 7/7 estruturas de seleção e 6/7 menus na mesma ordem;
execução 0/3 operandos efetivos. Nenhum prompt literal coincidente
nos 20 exemplos contra treino conhecido. Treino do próprio lote já
contém 7/7 estruturas do teste e da validação; 1/7 menus na mesma ordem
em cada split. Validação→teste: 4/7 estruturas. Isto não prova exposição
literal, memorização ou contaminação dos pesos; identifica limites da
avaliação de transferência. Resultados de tradução e execução devem
ser separados, inclusive erros classificados como wrong_numeric
(uma resposta de opção também é numérica).

A cadeia conhecida inclui 320 IDs únicos de treino (quatro lotes).
O ancestral mais antigo conhecido diz prior_experimental=true sem
identificar o seu próprio pai. A auditoria termina em
blocked_missing_ancestor_provenance; nunca presume a raiz fresca.
Os 320 exemplos não representam toda a exposição de adaptação,
e nada é inferido sobre pré-treino. Não admite um holdout como
independente nem carrega o modelo enquanto faltar esta prova.
Recuperar uma cadeia autenticável ou escolher candidato com raiz
explicitamente fresca; só depois congelar avaliação independente
por competência, com referências externas, sem treino answer-only repetido.

## Validação do código

`python -m unittest -v test_v45_semantic_audit`: 15/15 Windows,
15/15 Linux (mesmos testes, não 30 casos únicos); Linux é validação
direta, não despacho GRID. Regressões: opções inválidas, permutação,
máscaras de MOVE, aritmética modular, operações unárias, adulteração
de relatório/artefacto/lote, ciclo e ancestral ausente.
Hashes iguais nos dois nós:
- v45_semantic_audit.py: 32cd723471e68ad4cd53826b209e009652b6b77c5c63737d7aa185d35208ce6d
- test_v45_semantic_audit.py: b9499af42893e1b59b63ea74926859a964feecfd3263fcb92056a14aea443564

Executar o auditor com os argumentos root, candidate, report_sha, revision
usando gerador e verificador anterior locais. O CLI não deve ser
executado a partir de dados não autorizados. Não envia prompts, dados
de treino, modelos ou configurações. A saída só contém agregados e
identidades de execução; conservar evidências detalhadas localmente.
Sem alterações ao coordenador, treino, currículo ativo, routing,
gates, filas ou modelos. Mac não usado por margem de carga insuficiente.
Não foi medida latência Morpheus nem ganho de pesos.

Leitura técnica: Sainz et al., EMNLP Findings 2023,
https://aclanthology.org/2023.findings-emnlp.722/ (níveis e limites
da contaminação de benchmarks). Esta auditoria distingue tarefas
equivalentes de exposição literal; a fonte não valida os resultados locais.

Faithful PR #16 mantida: 77b099357c6fcd7bcbe4c2f2b354968f392a5036;
não houve mudança de runtime Faithful ou XTREME. Próxima hipótese
Faithful: qualificação isolada de IPL7/NMI, separada desta auditoria.
