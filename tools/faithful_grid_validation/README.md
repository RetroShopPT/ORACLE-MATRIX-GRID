# GRID × NEO68K Faithful — validação Linux F2.47

21/12/2026 — auditoria experimental, sem instalação em produção.

## Hipótese e resultado

O ensaio de BRA autocíclico deve reproduzir a diferença entre Faithful F2.46 e F2.47 num segundo nó, com as mesmas referências e o mesmo testemunho. Em F2.46, BRA.B 60FE é rejeitado no primeiro passo; F2.47 aceita BRA.B 60FE e BRA.W 6000 FFFE, com PC inalterado, CCR preservado e 10 ciclos nominais por instrução. Não confundir o PC sem progresso com uma execução não limitada: a API retira uma instrução e devolve o controlo.

| Medição no Linux x86_64 (GCC/G++ 15.2) | Referência F2.46 | Candidato F2.47 |
|---|---:|---:|
| Testemunho diferencial idêntico | saída 1 (primeiro caso rejeitado) | saída 0 |
| Passos a três referências | não concluído | 1024/1024 |
| Guardas de acesso recusado | não concluído | 192/192 |
| Tempo total de execução, incluindo processo/timeout/nice | 14,169 ms | 16,137 ms |

A referência termina cedo; os tempos **não são uma comparação de velocidade**. A evidência confirma portabilidade do candidato já publicado no PR [AmigaRecompKit #10](https://github.com/RetroShopPT/AmigaRecompKit/pull/10), não melhoria de pesos, nem precisão do modelo, nem certificação física de ciclos. O mesmo conjunto tinha sido executado no Windows; a repetição em Linux acrescenta independência de plataforma, não novos estados únicos. Sete testes unitários de aceitação/rejeição passaram no Linux e no ambiente de desenvolvimento isolado. Nove blobs de origem conferidos. Musashi e Moira têm revisões de código verificadas; os objetos pré-compilados foram identificados por SHA-256 e mantidos idênticos nos dois percursos, mas não foram reconstruídos a partir das fontes nesta execução. Não houve treino, mudança de modelos, instalação no coordenador nem alteração da fila.

## Reproduzir

Preparar um diretório isolado com os seguintes ficheiros do repositório autorizado AmigaRecompKit. Não copiar código de projeto para este repositório.

- F2.47 `da6d138fc01af8831594bb38a7a8387579d911ed`: `native/neo68k_runtime.c`, `native/neo68k_runtime.h`, `native/neo68k_exception.c`, `native/neo68k_exception.h`, `native/native68k.h`, `native/native_ea.h`, `native/native_arm64.h`, e `research/moira/faithful_bra_selfloop_differential.cpp` (nomes de ficheiro sem diretórios).
- F2.46 `913d0e8a818a4aa47ec0d8f345ba5b98b17f3683`: `native/neo68k_runtime.c` com nome local `baseline_runtime.c`.
- Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd` com objetos `m68kcpu.o`, `m68kops.o`, `softfloat/softfloat.o` e cabeçalhos; Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824` (regular, API virtual). Usar compilações confiáveis previamente preparadas; o runner não descarrega nem instala dependências.

```sh
python3 -B -m unittest -v test_faithful_probe.py
python3 -B faithful_probe.py \
  --sources /path/to/verified-sources \
  --musashi-source /path/to/Musashi \
  --moira-source /path/to/Moira \
  --musashi-build /path/to/Musashi-build \
  --moira-lib /path/to/libmoira.a \
  --output /path/to/new-evidence-directory
```

O último diretório tem de ser novo. Os testes rejeitam fontes alteradas, resultado incompleto, baseline incorreto, falhas/timeout e texto de sucesso com código de saída errado. O runner fixa fontes, copia os mesmos objetos de referência, compila sequencialmente, reduz prioridade CPU e limita tempo. O relatório JSON distingue execução real de facto de aprendizagem. Sem ligação de rede, sem credenciais, sem alterar ficheiros do projeto de origem.

## Integração GRID

Validado independentemente no nó Linux; o worker GRID atual admite apenas sondas fixas e não distribuiu este testemunho. O próximo passo é propor um tipo de tarefa fixo limitado a um manifesto aprovado e resultados verificáveis, com lease, timeout, limites de recursos, proveniência dos binários e sem comandos arbitrários. Não ativar no coordenador enquanto não for testado isoladamente. A fila de remediação OLIE, incluindo os pedidos de traces M68K, permanece pendente; este ensaio não mede aplicação pelo modelo a prompts independentes. Não misturar o testemunho de avaliação com treino.
