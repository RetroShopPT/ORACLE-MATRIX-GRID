# NEO V45 · Cobertura da extensão de sinal

Um teste pode ter tantos valores negativos como não negativos e nunca
isolar a mudança de sinal. Por exemplo, 5 e 0x8005 formam um par na palavra
baixa. Já 8 e 0x8009 diferem também noutro bit. Mesmo no primeiro caso,
as partes ignoradas dos registos ou a redação da pergunta podem variar.
Contar pares de palavras não garante uma experiência controlada com o modelo.

## Método

A função `coverage` recebe apenas linhas EXT.L verificadas na origem.
O chamador deve confirmar os manifestos e a separação dos ficheiros.
Fornecer explicitamente os registos de prática, o conjunto reservado e as
palavras de diagnóstico conhecidas. Uma lista vazia limita a análise a um
âmbito parcial. O relatório devolve contagens, sem linhas nem instruções para
alterar os bancos. A admissão permanece desativada.

1. Deduplicar os 16 bits baixos nas execuções de cada divisão.
2. Descontar as palavras do treino e depois da prática, como na referência.
3. Excluir as palavras vistas nos menus de avaliação e nas execuções comuns
   às duas divisões. Excluir de ambos os lados evita privilegiar uma divisão.
4. Subtrair as palavras reservadas e as de diagnóstico. Cada exclusão entra
   uma vez, pela primeira origem coincidente. Uma exposição num menu é uma
   precaução adicional e não demonstra treino sobre a resposta numérica.
5. Contar os dois sinais, o zero separadamente e os limites 0, 32767, 32768
   e 65535. A capacidade equilibrada é o dobro da menor contagem por bit de
   sinal. Os pares completos exigem também os mesmos 15 bits inferiores.

## Comparação de 30/12/2026

Base `5e749cf48fc91cc47a34e03d183602f9ee580892`. Duas gerações sintéticas
reconstruídas, com 4800 linhas de treino e 600 por divisão para esta operação.
A análise inclui 768 palavras dos dois ensaios de diagnóstico anteriores.
O teste aritmético exaustivo serve de referência interna. Não representa
exposição de um modelo aos 65 536 valores.

| Medida | Validação | Teste |
|---|---:|---:|
| Palavras distintas de execução | 180 | 180 |
| Após excluir treino na referência | 164 | 169 |
| Exclusões adicionais por menus de avaliação | 2 | 2 |
| Exclusões adicionais por execução comum | 1 | 1 |
| Exclusões adicionais por diagnósticos | 4 | 1 |
| Restantes | 157 | 165 |
| Positivos / zero / negativos | 83 / 0 / 74 | 83 / 0 / 82 |
| Capacidade equilibrada | 148 | 164 |
| Pares completos | 1 | 1 |
| Limites presentes | 0 / 4 | 0 / 4 |

Em 31 pares alternados com Python 3.12.16, o tempo por auditoria das duas
divisões passou de 76,684 para 44,717 ms na mediana e de 154,174 para
120,768 ms no P95. A análise conjunta percorre o treino uma vez. Os relatórios
têm campos diferentes e a comparação cobre apenas a auditoria em memória,
sem leitura dos bancos ou inferência. Os tempos referem o ensaio sintético
sem os dados locais de prática e avaliação reservada.

## Reprodução e limites

Executar `python3 -B -m unittest discover` e `python3 -B bench_ext_coverage.py`
nesta pasta. O exemplo público usa sete linhas sintéticas. Para comparar
divisões próprias, chamar `bench_ext_coverage.compare` com os mesmos argumentos
de `coverage`. As entradas reservadas não são distribuídas.

A estimativa de pares ainda possíveis é um limite superior condicionado às
fontes fornecidas. Os extremos já usados podem ficar nos testes de regressão.
Não devem contar como transferência inédita. Antes de preparar novos pares,
verificar as restantes origens e os registos completos de cada exemplo.
Nenhum banco criado, nenhum treino ou alteração de produção. Para reverter,
retirar os quatro ficheiros adicionados.
