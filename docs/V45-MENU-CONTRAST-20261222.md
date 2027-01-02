# OLIE / ARM64 V45 — diagnóstico de atalho nos menus

**22/12/2026 — laboratório, sem alteração operacional.**

Hipótese: a associação fixa entre a instrução M68K e o conjunto de quatro
opções ARM64 torna a tarefa de seleção resolúvel sem ler a instrução M68K.
A posição da resposta é baralhada; isso não elimina a associação do conjunto.

## Evidência do candidato experimental

O relatório do candidato `continuous-001242` regista Qwen2.5-Coder-1.5B,
validação interna 5→7/10 e teste 6→7/10. O ensaio verificou a impressão
digital do relatório, os artefactos e os splits de cinco execuções na
cadeia conhecida. Há 400 exemplos de treino conhecidos, 500 linhas
incluindo validação/teste, 350 menus, mas apenas 10 pares semânticos
(instrução correta, conjunto de opções). A linhagem termina num antepassado
sem proveniência explícita; não certifica independência.

| Diagnóstico nos splits reais atuais | Validação | Teste |
|---|---:|---:|
| Seleção / execução | 7 / 3 | 7 / 3 |
| Seleção cujo conjunto já existia no treino conhecido | 7/7 | 7/7 |
| Seleção cuja ordem também existia | 5/7 | 5/7 |
| Classificador aprendido apenas dos 56 menus do treino atual, sem opcode/operandos | 7/7 | 7/7 |
| Teto de um classificador que só observa opções e ordem | 7/7 | 7/7 |

A estratégia de menu com abstenção em execução reproduz os 7/10 do
candidato pós-treino. Isto **não** demonstra que a rede usou o atalho, nem
que falhou os três casos de execução: o relatório não discrimina os
acertos por família. Demonstra que o score agregado não distingue
competência de tradução de um atalho observável. A falta de proveniência
continua um bloqueio separado. Não foram efetuados novos pedidos ao modelo.

## Proposta experimental: contraste equilibrado

`menu_contrast.py` implementa uma avaliação estrutural fail-closed. Cada
grupo de quatro instruções partilha as mesmas opções; cada instrução é a
correta uma vez em cada uma de quatro rotações, gerando 16 casos. Exclui
grupos se qualquer par semântico já constar do inventário conhecido.
Exige cobertura mínima por instrução, conjunto completo das variantes,
ausência de duplicados e equilíbrio. A seleção é determinística.

No ensaio local: 6 grupos, 96 casos, pelo menos 2 grupos por instrução,
0 pares coincidentes com os 500 registos verificados. Uma estratégia
independente da instrução, mesmo conhecendo todos os rótulos, tem teto
24/96 (25%); a estratégia que escolhe sempre posição 1 também obtém
24/96. A referência determinística que recebe a instrução correta e
localiza a opção obtém 96/96 no mesmo percurso. O classificador treinado
nos menus anteriores abstém-se nos 96. A referência é uma verificação
da construção do teste, **não** uma avaliação da capacidade de tradução
da rede nem uma execução de instruções ARM64.

O teto de menu apenas desce de 100% nos menus reais a 25% neste desenho
contrastivo, em conjuntos diferentes deliberadamente, não numa comparação
de modelos. As três políticas foram verificadas no mesmo desenho
contrastivo. A melhoria demonstrada é da capacidade do teste para
distinguir o atalho, não da precisão do Morpheus.

## Reproduzir

```sh
cd labs/competency-v45-menu
python -B -m unittest -v
```

Para uma auditoria local, utilizar o verificador de proveniência existente
em `labs/competency-v45-lineage/v45_semantic_audit.py` com digest do
relatório aprovado. Regenerar os splits conhecidos com o mesmo gerador
e confirmar os hashes. Para cada linha de seleção validada, transformar
a opção correta e as quatro opções num `Case`; usar `fit_menu_only`
apenas nos menus de treino do candidato, `menu_only_score` nos splits
de seleção, e `contrastive_design` com pares excluídos de todos os splits
conhecidos. `validate_design`, `menu_only_ceiling` e uma política de
posição fixa verificam cobertura, equilíbrio e o teto alcançável.
Não transformar estas linhas em dados de treino.

Regressões: 11/11 Windows e 11/11 Linux, execução direta isolada sob
leases existentes (não despacho GRID). Testes de duplicação, opções
inválidas, variantes em falta, conflitos, cobertura impossível, abstenção,
reprodutibilidade e equilíbrio. Não houve instalação nem alteração do
currículo, gates, routing, modelos, versões ou serviços.

Limites: não é um holdout liberado: a ancestralidade é incompleta e os
lotes de prática V42 não são reconhecidos pelo parser de menus V45.
Abertura de uma avaliação válida exige raiz autenticada, exclusão de
todos os splits, prática, avaliações anteriores e auditoria de licenças.
As respostas de execução precisam de testes independentes e score por
família. A futura comparação de modelos deve preservar o holdout de
24 casos já aprovado (não o substituir por este desenho). Não publicar
prompts, respostas, sementes, artefactos ou configurações locais.

Próximo passo: antes de qualquer proposta de mudança do currículo ativo,
qualificar uma experiência de raiz explícita e holdout contrastivo
separado; avaliar modelo isolado vs ferramenta e regressões por família.
A comparação Llama/Qwen mantém a precedência no próximo ciclo elegível.
