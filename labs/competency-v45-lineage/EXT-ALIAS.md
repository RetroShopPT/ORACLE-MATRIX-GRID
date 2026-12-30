# NEO · Auditoria de EXT.L e SXTH antes da avaliação

Uma pesquisa por EXT.L ou SXTH ignora duas grafias A64 da operação de
extensão de sinal de 16 para 32 bits. Em registos W, SBFM usa o índice do
último bit e SBFX usa a largura. Partindo do bit 0, os valores corretos são
15 e 16, respetivamente. Trocar estes números altera o resultado para
alguns operandos. Os registos X ficam fora deste teste.

O módulo preserva as ocorrências literais e sinaliza também as duas formas
com operandos constantes simples, incluindo hexadecimal. A unidade de
contagem é o enunciado. Uma opção de escolha múltipla pode ser um distrator.
Uma ocorrência não demonstra que o modelo tenha visto uma execução nem que
haja interseção dos operandos. Abreviaturas não previstas, macros, sequências
de instruções e descrições em linguagem natural exigem revisão separada.

## Validação de 30/12/2026

Para cada combinação de W0 a W30 como origem e destino, o teste monta seis
instruções. Compara os bytes de cada uma com SXTH e verifica também a
codificação de referência dos dois registos. LLVM 17 e LLVM 19 concordaram
em 5 766 instruções cada. Foi feita montagem cruzada em Linux, sem executar
o objeto AArch64. O primeiro leitor de readelf confundia a coluna de texto
da última linha com uma palavra. A revisão limita a leitura às colunas de
bytes e exige o comprimento exato.

| Método | Deteções em 2 883 positivos | Falsos positivos em 2 883 negativos | P50 / P95 em ms |
| --- | ---: | ---: | ---: |
| Pesquisa literal | 961 | 0 | 3,193 / 10,481 |
| Com variantes A64 | 2 883 | 0 | 8,307 / 24,924 |

Tempos por lote de 5 766 enunciados, em 31 rondas alternadas com Python
3.12.16 em isolamento. O aumento de cobertura custa tempo adicional na
auditoria. Os 51 testes anteriores e 4 novos passaram. Os casos são
sintéticos e ficam excluídos de treino e de avaliação de modelos.

## Reprodução

Na pasta deste documento, executar

```sh
python3 -B -m unittest discover
python3 -B bench_ext_alias.py
python3 -B verify_ext_encoding.py
```

A última verificação requer as bibliotecas partilhadas LLVM 17 e 19 com
suporte AArch64 e GNU readelf em Linux. Referências de instruções
[SXTH](https://www.scs.stanford.edu/~zyedidia/arm64/sxth_sbfm.html) e
[SBFX](https://www.scs.stanford.edu/~zyedidia/arm64/sbfx_sbfm.html).

Para reproduzir uma auditoria local, fixar primeiro a revisão do gerador,
o SHA-256 independente do banco original e o número de linhas. Gerar de
novo em memória e chamar `audit_replay` com esses dois valores externos.
O módulo valida os bytes e analisa o campo prompt após descodificar JSON.
Dois bancos sintéticos de 60 000 linhas cada reproduziram os hashes
anteriores. Ambos deram zero ocorrências pelos dois métodos. Isto limita
a conclusão aos formatos pesquisados e aos bytes verificados. A reprodução
por si só não estabelece a licença, a linhagem do modelo ou a admissão.
Não há alteração do serviço, do catálogo ou dos critérios de aceitação.
