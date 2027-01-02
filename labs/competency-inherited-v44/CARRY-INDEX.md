# NEO · Preparação da avaliação M68K em 30 de dezembro de 2026

A revisão `1c192ea28faa8f07f11bee6678866f75906787bb` detetava pares
equivalentes de ADD.B ao avaliar o transporte. Ao preparar a avaliação,
guardava a projeção original, voltava a normalizá-la e copiava o banco
para os conjuntos de exclusão. A hipótese foi eliminar essas cópias e
a segunda normalização sem alterar os exemplos selecionados.

O índice existe durante uma preparação. Valida cada nova pergunta antes
de inserir a chave num conjunto. Em Python, uma coordenada booleana pode
comparar igual a um inteiro e escapar à validação se a ordem for invertida.
Perguntas desconhecidas no banco gerado interrompem a preparação.
No banco antigo, mantêm a proteção por texto exato. Só a consulta do
transporte ADD.B admite trocar os operandos nesta regra. A pertença ao
banco não comprova utilização em treino.

## Comparação no mesmo percurso

Linux isolado, Python 3.12.16, 300 fragmentos simulados por preparação,
20 casos novos e 20 de regressão. Inclui geração, leitura e escrita de
ficheiros temporários. Por versão e tamanho, 10 aquecimentos, 100 medições
alternadas, depois 7 ensaios separados com tracemalloc. P50 é a mediana.
P95 e P99 são as posições 95 e 99 da série ordenada. A memória é a
mediana do pico de bytes rastreados pelo Python. Os valores podem variar
com a carga e o sistema de ficheiros.

| Projeção e entradas | P50 em ms | P95 em ms | P99 em ms | Pico em bytes |
|---|---:|---:|---:|---:|
| Teste, 1 024 | 6,79 → 5,88 | 8,90 → 7,19 | 14,13 → 8,08 | 1 463 922 → 1 463 842 |
| Teste, 8 192 | 38,71 → 28,45 | 51,88 → 35,75 | 71,36 → 48,09 | 5 371 320 → 3 813 156 |
| Local, 1 024 | 11,06 → 9,73 | 14,19 → 11,68 | 15,29 → 13,26 | 1 463 950 → 1 463 870 |
| Local, 8 192 | 53,46 → 41,28 | 79,37 → 62,72 | 96,45 → 74,01 | 5 259 536 → 3 813 081 |

Para repetir as duas primeiras linhas, usar a pasta deste laboratório
e uma cópia local revista do mesmo diretório na revisão de referência.
O comando importa código dessa cópia. Usar apenas fontes de confiança.

```sh
PYTHONHASHSEED=0 python3 -B bench_carry_index.py ../baseline
```

As outras linhas usam uma cópia verificada do projetor local apenas para
ADD.B e o projetor de teste para os controlos. A referência de respostas
na simulação é sintética. Os bancos têm muitas projeções repetidas
devido à truncagem a oito bits. O tamanho corresponde a linhas de entrada.
Num banco com poucas repetições a redução de memória pode ser diferente.

## Verificação e limites

- A primeira comparação detetou diretórios temporários aleatórios no
  manifesto. A simulação passou a usar uma subpasta com nome estável
  nas duas versões. Nenhum campo foi retirado da comparação.
- Mesmo resumo SHA-256 do JSON completo por tamanho nas duas versões.
  Com o projetor local, 74 comparações adicionais de 64 entradas
  coincidiram, com 37 sementes e duas origens do banco. As somas
  254, 255, 256 e 257 cobrem as quatro faixas em torno do transporte.
- 192/192 exclusões e 32/32 controlos preservados. A bateria passou
  de 186/186 para 192/192 testes com quatro referências C compiladas.
- O ganho medido incide na preparação. A memória com 1 024 entradas
  ficou praticamente igual. A medição não abrange a latência do chat,
  a precisão do modelo nem a independência de um conjunto real.
- Manter em laboratório. Antes de usar o índice em dados autorizados,
  comparar a distribuição das chaves e confirmar a separação da
  linhagem por família. Para recuar, voltar à revisão de referência
  numa cópia isolada. Sem alteração de serviços, treino ou promoção.
