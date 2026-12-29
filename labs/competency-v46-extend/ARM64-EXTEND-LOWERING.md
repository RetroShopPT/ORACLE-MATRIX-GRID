# ADDX/SUBX M68000 -> ADCS/SBCS AArch64: ensaio de lowering

**Âmbito:** operações de registo B/W/L, sem memória, predecremento, exceções,
trace/IRQ, emissão pelo AmigaRecompKit ou promoção. A referência direta
`extended_ccr.py` (PR #78, commit d3afb7372981a673120bea4640a441322a27522c,
SHA-256 5aeaa4b94314779bb5b2179ccff5591815599332beb3bdbdc3722b5d22ab2715)
permanece intacta. A candidata fornece uma representação verificável da
tradução, não uma melhoria de pesos nem uma recompilação completa.

Para uma largura n, deslocar os operandos para os bits superiores de W,
com k=32-n. Em ADCS, preencher os k bits inferiores de um único operando
com uns; assim o carry de entrada X é propagado para a largura útil.
Em SBCS, preencher ambos com zeros e iniciar C=1-X; o borrow propaga-se
para a largura útil. Ler o resultado deslocado de volta, conservar N/V,
converter C na subtração e calcular Z_m68k = Z_antigo AND resultado==0.
O Z ARM não é suficiente, mesmo que o resultado útil seja zero. Conservar
os bits altos de Dn nas escritas byte/word.

Exemplo: ADDX.B 0xff+0+X=1 produz resultado 0, C=X=1; ADDX.B 0+0+X=0
com Z anterior 1 tem Z_m68k=1 mas Z ARM=0 devido ao preenchimento.
SUBX.B 0-0-X=1 devolve 0xff, C=X=1 e C ARM=0. Estas são ilustrações
sintéticas, não entradas autorizadas para treino.

## Reprodução e resultados

- `python -B -m unittest test_extended_ccr test_overflow_identity test_arm64_extend_lowering -q`
- `python -B bench_arm64_extend_lowering.py --rounds 51`
- 28/28 testes aprovados (6 referência, 10 identidade anterior, 12 novos).
  Referência independente C bit-serial: 557 632 comparações por implementação
  do lowering (modelo Python e backend C portátil), 18 contraexemplos adicionais,
  4096 cadeias multiword no modelo e 1536 escritas de registo preservadas.
  Os casos de regressão anteriores não contam como exemplos novos.
- Corpus sintético separado de 24 576 vetores: baixar operandos à largura
  de 32 bits sem preenchimento, mesmo convertendo C/Z, errou flags em
  11 272 casos; lowering corrigido, 0 divergências da referência direta.
  Diagnóstico ingênuo, **não** baseline de produção.
- Percurso completo sintético de resposta, referência direta vs lowering
  modelado: 51 pares por corpus, resultados incluindo formato e fallback
  idênticos. 768 pedidos suportados P50/P95 5,130/7,711 -> 6,342/9,950 ms;
  1536 mistos 8,411/15,361 -> 9,472/15,568 ms (Python 3.12.16, x86_64).
  Não há melhoria de latência. Custo do modelo de instrução, não medida
  do código nativo nem end-to-end Morpheus.

O backend C opcional usa ADCS/SBCS inline ASM em AArch64 GCC/Clang, com
`arm64_native_available()` para distinguir o caminho nativo. Neste ensaio
x86_64 foi compilado e exercitado **apenas o fallback C portátil**.
Não se declara que o ramo ASM compilou ou foi executado. Validação futura
em ARM64 elegível, incluindo compilador, desassemblagem, execução diferencial,
comparação com Musashi/Moira em revisões fixadas e semântica de memória,
antes de integrar no recompilador. Sem treino, clearance ou produção.

## Referências técnicas

- [Arm A64 ADCS](https://support.arm.com/documentation/111108/2025-12/Base-Instructions/ADCS--Add-with-carry--setting-flags-?lang=en): variante W e NZCV.
- [Arm A64 SBCS](https://support.arm.com/documentation/111108/2026-09/Base-Instructions/SBCS--Subtract-with-carry--setting-flags-): subtração de 1-C.
- [Motorola M68000 Family Programmer's Reference Manual](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf): ADDX/SUBX, flags e tamanhos.
