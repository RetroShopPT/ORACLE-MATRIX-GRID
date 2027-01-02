# Avaliação por etapas — deslocamento M68K (21-12-2026)

Continuação experimental do piloto anterior (PR #28, 6e1b327). Hipótese:
avaliar explicitamente byte baixo, extensão de sinal, soma e redução modular
permite localizar erros que a pontuação do resultado final não revela.
O âmbito é um exercício aritmético definido, não a semântica fetch/prefetch/DBcc.

## Método e resultados

- Formato experimental único: quatro inteiros decimais, separados por vírgulas.
  O avaliador distingue formato, cada campo, resultado final e traço integral;
  não atribui causa de erro a uma resposta malformada.
- Referência C independente, compilada com avisos tratados como erros:
  2 048 combinações determinísticas por nó, preservando as mesmas fronteiras.
- Injetar uma alteração unitária em cada um dos quatro campos de cada vetor:
  8 192 casos sintéticos distintos. No mesmo conjunto, a projeção final-only
  deixou passar 6 144 (75%); a pontuação do traço detetou e localizou 8 192/8 192.
  Isto demonstra sensibilidade do avaliador, não uma taxa de erro de um LLM.
- Windows (MSVC 2022): 5/5 grupos, após usar scanf_s para portabilidade MSVC;
  Linux (cc): 5/5 grupos. São os mesmos casos, não somados como novos exemplos.
  Execução direta em staging, não despacho GRID.
- 30 exemplos de prática anteriores reformatados em alvos estruturados;
  10 casos novos de validação e 20 casos novos de teste independente.
  Os 60 traços completos concordaram com C. Sobreposição por chave projetada
  zero face ao banco v42 de 60 000 linhas, prática M68K e dois holdouts
  anteriores verificados; sem garantia sobre outros corpora ou pré-treino.
  Os conjuntos, identificadores e hashes ficaram exclusivamente locais.
- Tentativa de baseline real Qwen2.5-Coder 1.5B, split de validação, 32 tokens,
  modelo/quantização fixados, adiada por worker_lock_timeout: não houve
  inferência, treino ou avaliação do holdout por este ensaio.

## Seguimento

Retomar apenas com lease e limites existentes. Fixar prompt, formato e orçamento
idênticos antes/depois; testar a validação, treinar candidato isolado com
supervisão explícita dos passos e dados autorizados, comparar base/candidato
sobre os mesmos 20 casos inéditos, reportar acertos por campo, formato, traço,
resultado final, latência e regressões externas. Não usar os testes para treino,
não repetir o treino answer-only rejeitado. Sem promoção, merge, novo
coordenador, alteração de routing ou de currículo ativo neste ciclo.

Executar os testes a partir de labs/competency-signed-displacement:
```sh
cc -std=c99 -Wall -Wextra -Werror -O2 reference_steps.c -o reference_steps
python -m unittest -v test_structured_steps
```
MSVC: cl /W4 /WX /O2 reference_steps.c /Fe:reference_steps.exe
