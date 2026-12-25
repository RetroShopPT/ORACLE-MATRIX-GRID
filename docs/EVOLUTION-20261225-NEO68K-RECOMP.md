# NEO/NEBU — recompilação sintética M68K (25-12-2026)

Experiência isolada, sem despacho GRID ou instalação em produção.

- AmigaRecompKit PR #18 (draft), commit `d6e8a6809dc42b40f7486b9b1cf16fb0e914874e`, base PR #17 `8712b7982666b46135f352ea9892ab89661e89bd`: https://github.com/RetroShopPT/AmigaRecompKit/pull/18
- Duas disposições binárias originais da mesma família de programa: função principal, leitura de palavras, extensão de sinal, BSR/RTS, DBRA, soma e escrita RAM. Sem dados de jogos, ROMs ou binários privados.
- Referência manual de 18 sites versus extração estática de 18 sites a partir de quatro intervalos de código explícitos, com SHA-256, allowlist estreita e validação de limites. Cabeçalhos C AOT byte a byte idênticos.
- Em cada percurso, 1024 execuções completas, 104448 fronteiras de instrução, estado D/A/SR/PC, RAM e resultado matemático coincidentes com Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`. 1078272 ciclos modelados, zero divergências nesse modelo.
- Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824`: 104448 fronteiras de estado e RAM coincidentes por percurso; 16896 diferenças de tempo no opcode D082 ADD.L D2,D0. 1112064 ciclos Moira; 1078272 AOT/Musashi. O manual oficial MC68000, tabela 8-4, nota **, exige oito ciclos base para endereçamento por registo direto/imediato nas operações longas abrangidas: https://www.nxp.com/docs/en/reference-manual/MC68000UM.pdf. Não declarar equivalência temporal Faithful; sem medição em hardware físico.
- 12 testes de extração, 16 guardas runtime por percurso, 4 executáveis de regressão nativos existentes aprovados no host independente x86-64. O backend aritmético ARM64 físico não foi executado. Repetições e variantes não são aprendizagem, não contam como novos exemplos de treino.
- Sem ganho de latência demonstrado: código gerado idêntico, timings curtos variáveis; sem treino, avaliação independente de pesos, alteração de routing ou promoção.

**Próxima hipótese:** qualificar temporização de ADD/SUB/AND/OR long de registo direto/imediato em modo experimental separado, preservando comportamento Musashi-compatible e XTREME. Só propor correção Faithful depois de matriz de regressões e referência oficial, e validar Windows/ARM64 quando os gates existentes permitirem. Manter estes fixtures em avaliação, sem admissão automática a treino.
