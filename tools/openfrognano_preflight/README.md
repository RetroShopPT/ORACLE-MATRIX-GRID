# NEO: qualificação de metadados do OpenFrogNano (24/12/2026)

Hipótese única: rejeitar antes de qualquer download as identidades de modelo,
quantização e runtime inconsistentes. Não é alteração a gates ativos.

- Fonte Tiiny/OpenFrogNano-4B e dataset Tiiny/OpenFrogNano-Tasks: Apache-2.0
  segundo metadados oficiais, revisões fixadas no código.
- Quantização comunitária bartowski/Tiiny_OpenFrogNano-4B-GGUF, Q4_K_M:
  2 736 583 328 bytes, SHA-256 LFS esperado fixado; a declaração de base
  não prova qual revisão exata da fonte foi convertida.
- A primeira tentativa real bloqueou corretamente: b12969, versão mínima
  referida pelo quantizador, é prerelease. Não foi alterado esse estado.
- A release estável v1.2.0 tem apenas nightly-tag.txt. Conteúdo de 7 bytes
  e SHA-256 validados, aponta a b13368. API Compare: b12969 -> b13368
  399 commits à frente, zero atrás; v1.2.0 -> b13368 idênticos no commit
  7b923e60af99239b876f33c192b736623ab573cf. O artefacto nightly continua
  explicitamente marcado prerelease; não é aprovação de produção.
- Fixados dois ZIP CUDA 12.4 x64 (780 986 837 bytes no total) por nome,
  tamanho, digest publicado e URL oficial. A RTX 4000 requer capacidade
  CUDA 7.5; executar o runtime e verificar compatibilidade real ainda
  pendentes. Não há ficheiros de pesos ou binários neste PR.

## Teste
No perfil experimental Windows, Python 3.12:
```
python -B -m unittest -v
python -B preflight.py
```
4 grupos unittest, 27 casos de metadados (positivos/negativos), 3/27
no comparador experimental nome+tamanho e 27/27 com pinagem e linhagem;
24 resultados incorretos evitados no conjunto sintético. Não é baseline
do código de produção, nem ganho de precisão do modelo. Uma execução
real de metadados fixados foi aprovada após ajustar a escolha do runtime
à associação estável oficial; a primeira tentativa foi rejeitada pelo gate.
A execução real não verifica bytes de ZIP/GGUF, inferência, throughput,
latência do modelo ou dados de treino. O JSON de saída mantém essas
aprovações falsas; nenhum corpus foi admitido.

Próximo: em janela autorizada, descarregar o runtime isoladamente com
hash/tamanho, verificar binário e dispositivos sob o lease existente;
só depois descarregar e verificar o Q4, executar benchmark comparável,
sem serviço novo, promoção ou execução de código produzido pelo modelo
fora de sandbox. Dataset permanece pendente de análise de proveniência,
licença e contaminação. Não usar os 794 exemplos de treino para o holdout.
Rollback: remover apenas o perfil experimental criado para este ensaio
quando inativo; nenhuma mudança de produção, interface, drivers ou gates.
