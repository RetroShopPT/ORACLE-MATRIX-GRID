# Validação nativa do SenseNova-Decision-4B — 24/12/2026

**Âmbito experimental, sem integração ou promoção.** Fonte pública
`OpenSenseNova/SenseNova-Decision@757d60d89cd1759679ca64eee1ab281520644e58`.
Pesos e projetor da revisão GGUF `5a48aa9b76fe585a7a1a0f2e1c5231e98895ff05`.
MSVC 14.44, CUDA portátil 12.9.1, SM75, Q4_K_M + F16 mmproj.

## Referência e candidato

- Referência: build anterior interrompido em 60/328 com C1083 por ausência
  de `nvml.h`; executável não disponível. O probe MSVC isolado da alteração
  anterior passou de erro 2 a saída 0 com o cabeçalho oficial validado.
- Retoma incremental, mesma árvore de origem e configuração, 2 threads:
  268/268 passos, exit 0, 3674,062 s, 0 erros fatais, stderr vazio.
  Executável 76 792 320 bytes,
  SHA-256 `9b083df47a47349ded9ba866e12130058d7a77703524d6a797906af93ad0812d`.
  O tempo incremental não é comparável com um full build; avisos do
  compilador continuam presentes. Sem alteração de driver ou sistema.
- Probe nativo sem modelo: cinco casos (3 help, 2 negativos) **5/5**,
  códigos 0/0/0/2/2 e streams corretos; latências após primeiro help
  219/172/203/203/187 ms. O primeiro help separado demorou 6,063 s.
  Não são latências de inferência.
- Uma inferência real isolada autorizada, exemplo oficial inglês
  `examples/en/image.json`,
  SHA-256 `f56ec9b87c261537a3a11eb8f57493157daac1afa21e7d6c919d20981ec4efe0`.
  Modelo + projetor explícitos, contexto limitado a 2048 tokens, lease
  concluído, 1287 tokens de input. A resposta JSON nativa validou os dois
  campos esperados: escolha **left**, IoU de localização **0,969793**
  (limiar oficial 0,6), saída 0, stderr vazio.
  Tempo total do subprocesso (inclui carregamento): **7,265 s**;
  com admissão: 7,484 s. VRAM usada amostrada: 929 MiB antes,
  pico 4657 MiB (13 amostras; não é máximo exato).
- A melhoria demonstrada é a disponibilidade de inferência visual inicial
  no binário, não uma comparação de precisão com outro modelo.
  Uma amostra de fornecedor não é holdout independente; P50/P95/P99,
  TTFT, RAM de pico, robustez, falsos positivos e baseline determinística
  comparável continuam por medir. Não houve despacho nativo via GRID,
  atualização de pesos, versionamento, integração/ativação ou deploy.

## Verificação reproduzível

`python -B -m unittest -v` neste diretório: 11 testes de código; probe
nativo resultou em 5/5 no Windows. O checker puro reproduz a fórmula de
IoU e acrescenta rejeições de schema a um conjunto sintético; não afirma
replay do JSON bruto do modelo (não arquivado). Não execute o probe numa
revisão de fonte não inspeccionada: os cinco argumentos são seguros porque
o main fixado sai antes de inicializar o backend sem modelos.

`python check_native_cli.py <executavel> <diretorio-runtime>`
não executa modelos nem inicia serviços. A avaliação oficial do exemplo de
imagem foi feita por um checker inline independente; o checker puro em
`check_official_vision.py` reproduz os critérios e reforça validação de
tipos/valores finitos. É uma proposta/teste, não integração NEBU.

**Próxima prioridade:** completar avaliação real com exemplos oficiais de
texto, escolha e negativos, casos visuais inéditos e baseline verificável,
repetições suficientes para latência, uma carga GPU com os gates e recursos
confirmados. Preservar a prioridade interativa; não ativar especialistas
até aprovação dos testes end-to-end do adaptador limitado e fallback.
