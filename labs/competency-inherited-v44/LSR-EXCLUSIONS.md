# NEO · Revalidação de controlos M68K

Em controlos emparelhados de LSR.W #1, comparar a palavra baixa completa de cada operando com o histórico. Se uma metade coincidir, excluir o par inteiro. No ensaio sintético, 40 coincidências atingiram 30 pares. Substituir os dois membros de cada par eliminou as coincidências e manteve 540 dos 600 casos na posição original. Validar o novo conjunto de raiz e repetir as medições sem misturar versões.

## Limites e reprodução

O ensaio usa dados artificiais. Dez pares têm ambos os membros presentes no histórico e vinte têm apenas um. Os bits altos distinguem valores que representam a mesma palavra. O diagnóstico aplica a mesma comparação por palavra antes e depois. As etiquetas correspondem ao bit 0 e a posição de cada etiqueta mantém-se. Cada par novo partilha os outros 31 bits. A referência em C e o fundamento da operação constam de [LSR-PAIRS.md](LSR-PAIRS.md).

A função recebe o resumo SHA-256 da lista ordenada de operandos segundo a serialização de lsr_pairs.digest. O chamador verifica separadamente os ficheiros, a proveniência e a cobertura das fontes. Fornecer os operandos da operação indicada, separar bancos já existentes de projeções e manter os casos de avaliação fora do treino. Uma previsão de colisão futura não demonstra exposição anterior. Um resultado sem colisões só vale para as fontes verificadas.

Conservar o original e guardar a variante separadamente antes de qualquer inferência. Se faltar uma fonte, uma avaliação independente da raiz ou uma autorização de recursos, manter a admissão pendente. Nenhum código desta experiência escreve na fila ou no currículo. Reverter o commit remove apenas o diagnóstico, os testes e esta nota.

```sh
python3 -B -m unittest discover
python3 -B bench_lsr_exclusions.py
```
