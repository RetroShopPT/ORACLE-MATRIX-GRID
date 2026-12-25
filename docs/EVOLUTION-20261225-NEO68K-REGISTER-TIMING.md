# NEO68K / NEO — qualificação temporal experimental MC68000 (25/12)

Hipótese única: resolver a discrepância de temporização nominal D082 descoberta
na [PR #18](https://github.com/RetroShopPT/AmigaRecompKit/pull/18),
sem alterar a estratégia ativa. A [PR #19](https://github.com/RetroShopPT/AmigaRecompKit/pull/19)
(draft, commit `57f2eed36b3e303aabfdbad2960cf204ba38a86c`) implementa um
seletor experimental aplicado **após** uma chamada AOT exata bem-sucedida.
O comportamento predefinido compatível com Musashi, XTREME e o runtime
Faithful existente permanecem inalterados.

Referências fixadas: Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`;
Moira `990e3d574a12bfed5d8c8a7868ca9afb371a2824`;
[manual MC68000, tabela 8-4](https://www.nxp.com/docs/en/reference-manual/MC68000UM.pdf).
Executor independente x86_64, GCC 14.2.0, C portátil. As fontes das referências
foram previamente verificadas por blob; sem execução Windows/ARM64 nem
despacho GRID nesta experiência.

| Medição no mesmo percurso | Referência atual | Candidato opt-in |
|---|---:|---:|
| Matriz: casos comparados (1 152 encodings × 116) | 133 632 | 133 632 |
| Divergências de D/A, SR/CCR, PC, RAM contra ambos | 0 | 0 |
| Divergências de relógios nominais contra Moira/manual | 29 696 | 0 |
| Divergências de relógios nominais contra Musashi | 0 | 29 696 |
| Relógios AOT na matriz | 638 464 | 697 856 |
| Programa sintético: execuções completas, 2 layouts | 1 024 | 1 024 |
| Programa: fronteiras de instrução comparadas | 104 448 | 104 448 |
| Programa: diferenças temporais com Moira | 16 896 | 0 |
| Programa: diferenças de estado/RAM/soma | 0 | 0 |
| Programa: relógios AOT | 1 078 272 | 1 112 064 |

A alteração abrange apenas ADD/SUB/AND/OR.L com origem e destino em registos
de dados: 256 primeiros words, 7 424 observações por família longa. A nota **
do manual prevê 8 relógios nominais nestes casos, em vez de 6. CMP/EOR e
larguras byte/word são controlos; não há correção de outros endereçamentos.
O seletor preserva a abstenção (0) e valores já corrigidos ou inesperados.
O checksum da matriz foi `94fc8c43` nos dois percursos e o dos dois layouts
`cd54553e` em ambos. O Moira coincide na temporização nominal dentro da
amostra; Musashi diverge intencionalmente nesta política separada.

Regressões: 458 752 verificações exaustivas do seletor, 2 304 rejeições de
chave por percurso matricial, 16 guardas por percurso do programa,
12 testes Python e 4 executáveis de regressão nativos aprovados; 2 000 162
comparações 32-bit e 4 262 468 de 8/16-bit na variante portátil.
A variante predefinida sem Moira também foi recompilada e executada; a
ativação experimental sem qualificação Moira foi rejeitada pelo compilador.
Os nove ficheiros da PR foram relidos e os hashes Git coincidiram.

**Aprendizagem técnica:** equivalência de estado não implica temporização
correta; um emulador não é árbitro universal. Comparar por opcode, modo e
largura; preservar a política estável; verificar com referência independente e
o manual. Uma resposta assistida por ferramentas não demonstra aprendizagem
dos pesos. O benchmark é sintético e não deve entrar no treino ou ser contado
como novas tarefas únicas nos dois percursos.

**Limites:** nenhuma alteração, instalação ou modelo promovido em produção;
não há ganho de latência Morpheus ou velocidade de execução demonstrado.
Os relógios adicionais corrigem uma subcontagem, não representam aceleração.
A interface temporal experimental é usada exclusivamente nos witnesses;
não declara precisão de bus/prefetch/IRQ/trace, hardware ou
recompilação genérica. A integração no runtime depende de qualificação
adicional e aprovação quando aplicável. Retomar a hipótese OpenFrogNano
apenas sob os gates existentes; qualificar as restantes formas temporais,
ARM64 nativo e dispatch GRID com lease numa próxima hipótese elegível.
