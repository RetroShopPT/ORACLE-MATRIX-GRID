# NEO v44 · verificação das respostas M68K históricas

Uma projeção pode identificar os operandos certos e continuar associada
a uma resposta errada. Um resumo SHA-256 fixado depois desse erro também
confirma os bytes errados. O ensaio testa se recalcular a resposta e a
identidade de cada linha permite detetar o erro antes de usar as projeções.

O controlo combina o verificador de projeções da revisão
`385585aef488070d6d3fefe8e4ba8399332b8459` com a mesma comparação do
SHA-256 dos bytes que a variante usa. Os dois percursos recebem os mesmos
dados. Cada lote negativo contém uma única resposta com o bit menos
significativo trocado antes da fixação do resumo. Os operandos permanecem
intactos. As 96 perturbações usam as mesmas 96 linhas de origem.

| Medida | Controlo | Com recálculo |
|---|---:|---:|
| Lotes com erro rejeitados | 0/96 | 96/96 |
| Linhas preservadas no lote válido | 96/96 | 96/96 |
| P50 por lote (µs) | 120,614 | 855,040 |
| P95 (µs) | 1 264,682 | 3 532,245 |
| P99 (µs) | 2 664,995 | 6 093,870 |

Python 3.12.16 em ambiente isolado, duas rondas de aquecimento e 100
pares em ordem alternada. Tempos em memória para o lote válido, incluindo
a verificação dos resumos e excluindo a geração dos casos e as referências
C. Os percentis usam a posição ordinal superior. A verificação adicional
tem um custo. A amostra é pequena para estimar a cauda da distribuição.

## Âmbito e contraexemplos

As três referências C calculam bit a bit as respostas de 32 casos por
família. A soma de 1 e 65 533 com transporte de entrada 1 produz 65 535,
sem transporte de saída de 16 bits. Aumentar o segundo operando para
65 534 muda o transporte para 1. Esta projeção nunca conta como ADD.B.
Na extração, o bit 0 e o bit 1 de 3 valem ambos 1, mas as posições têm
identidades distintas. A substituição de quatro bits inclui as posições
inferior e superior da palavra de 32 bits.

`checked_legacy_snapshot(raw, streams, pins, expected)` aceita apenas uma
exportação normalizada local não vazia até 8 MiB em JSONL ASCII, com LF
final opcional e até 1024 bytes por linha. Exige exatamente quatro campos
de texto únicos, `domain`, `family`, `prompt` e `answer`. Só aceita o domínio
`m68k` e as gramáticas existentes de `carry`, `field` e `merge`. Preserva
a ordem e a multiplicidade. Uma resposta ou projeção inválida interrompe
a leitura na primeira divergência, sem expor o conteúdo no erro.

O chamador deve obter o SHA-256 da exportação e os cinco pares de contagem
e resumo de projeções por via independente. Não registar as chaves devolvidas.
Só a categoria `legacy` é reconciliada com as linhas neste percurso. Não
omitir linhas desconhecidas para obter um resultado positivo. O formato
dos bancos reais, a completude, a proveniência e a separação dos conjuntos
continuam por verificar. Não há admissão de dados, treino, alteração da
produção, medição do MORPHEUS ou conclusão sobre aprendizagem do modelo.

## Reprodução

Na pasta deste ensaio, com Bash, Python e um compilador C11, executar

```bash
set -e
out=$(mktemp -d)
for key in legacy_field_reference legacy_carry_reference legacy_merge_reference arm64_ubfiz_reference
do
  cc -std=c11 -O2 -Wall -Wextra -Werror "$key.c" -o "$out/$key"
  export "${key^^}=$out/$key"
done
python3 -B -m unittest discover
python3 -B bench_legacy_rows.py
```

Passaram 222 testes anteriores e oito novos. Os casos são sintéticos,
originais e exclusivos de diagnóstico. O teste fixa o SHA-256 do lote.
A experiência é opcional e pode ser retirada sem alterar o percurso
anterior. O passo seguinte é confirmar o contrato de exportação com uma
fonte autorizada sob reserva válida e medir as linhas sem cobertura.
