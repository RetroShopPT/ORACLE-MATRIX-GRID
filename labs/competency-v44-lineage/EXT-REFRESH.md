# M68K v44 · Revalidar EXT.W após novo treino

Um painel independente para um adaptador pode perder essa propriedade quando um descendente recebe outro lote. Mantemos a referência anterior intacta e registamos a nova revisão antes de qualquer inferência.

## Caso reproduzido

A referência tinha zero colisões com três lotes verificados. O quarto lote contém um exemplo de treino com o mesmo byte relevante de uma pergunta EXT.W. O painel completo passou a ter uma colisão em 100. A seleção curta de 20 continuou sem colisões. Este ensaio não mede a precisão de um modelo.

Segundo o [M68000 Programmer’s Reference Manual da NXP](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf), na instrução EXT.W o bit 7 é copiado para os bits 8 a 15. Para uma pergunta sobre a palavra baixa, mudar só os bits altos do registo mantém a mesma entrada efetiva. Por exemplo, 0x00000080 e 0x12345680 dão ambos 0xFF80. O vizinho 0x12345681 dá 0xFF81, preservando o sinal. Comparar apenas o texto permitiria a primeira repetição.

## Ensaio isolado

1. Revalidar externamente cada elo e artefacto, os hashes do gerador, das divisões e dos quatro lotes ordenados do descendente à raiz. Excluir exemplos de origem incerta. Recuperar o painel anterior pelo hash e os 200 controlos, como em [LINEAGE-PANEL](LINEAGE-PANEL.md).
2. Chamar `refresh` com os lotes, o manifesto de referência, a projeção por pergunta e o gerador v44. O código verifica as exclusões em treino, validação e teste. Para EXT.W pesquisa os sete bits inferiores por número de bits alterados e depois por máscara. Mantém o bit de sinal e os 24 bits superiores. Não consulta respostas para selecionar o substituto.
3. Rejeitar sem publicação se faltarem alternativas, se outras famílias colidirem ou se a referência independente discordar. Comparar novamente os dois painéis e os lotes pelo mesmo percurso C11. Em comparações futuras, voltar a avaliar ambos os modelos no mesmo painel revisto.

Na revisão derivada, as colisões caíram de 1 para 0. Só a posição 45 (base zero) mudou, por um bit. Os outros 99 casos ficaram na mesma ordem. Houve 856 correspondências em 856 comparações com C11, incluindo 400 linhas dos lotes, duas leituras de 100 casos e uma passagem pelos 256 bytes. Há repetições entre os conjuntos.

Executar `python -B -m unittest -v` nesta pasta. Os testes incluem os 256 bytes em três padrões de bits superiores, saturação, colisões em vários lotes e controlo de regressões do painel anterior. A garantia restringe-se aos lotes e controlos verificados. Não autoriza usar um adaptador herdado no avaliador de candidatos sem antecessor. Para reverter, descartar apenas a revisão derivada. A referência original permanece disponível para a linhagem anterior.
