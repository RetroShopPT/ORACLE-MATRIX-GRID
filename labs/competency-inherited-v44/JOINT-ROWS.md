# NEO v44 · verificação conjunta de prática e histórico

A hipótese é que duas verificações sobre as mesmas cinco origens podem
partilhar uma só cópia das projeções sem perder a deteção de erros.

O controlo chama os dois validadores de `2a3aacc54b66b03e27444ae6a10cc9852e58722e`
e compara as cópias devolvidas. É uma composição experimental das funções
existentes. Não há evidência de que este custo exista no percurso ativo.

A variante `legacy_rows.checked_joint_snapshot` verifica o resumo da
exportação histórica, chama o validador de prática e usa a cópia que
ele devolve para verificar cada resposta histórica. Assim, a verificação
das contagens e dos resumos das cinco origens passa de duas para uma.
Não há reutilização entre chamadas. Manter as entradas estáveis durante
a chamada, usar resumos de origem independente e nunca registar as
chaves devolvidas. A cópia não substitui uma transação sobre os ficheiros.

## Correção

O lote sintético tem 30 linhas M68K e 30 ARM64 de prática, mais 96 linhas
M68K históricas com respostas calculadas por três referências C. Em cada
um de 156 lotes de teste, altera-se o bit menos significativo de uma única
resposta antes de calcular o resumo do ficheiro. Ambos os percursos
rejeitaram 30/30, 30/30 e 96/96 erros e devolveram as mesmas projeções
para as 156 linhas intactas. São os mesmos exercícios dos testes de origem.

Os sete testes novos cobrem também a alteração das listas após a cópia,
resumos incorretos, reordenação com resumos válidos e equivalência do
diagnóstico de sobreposição. Passaram os 230 testes anteriores e os sete
novos. As três origens restantes têm verificação de projeções apenas.
O ensaio não estabelece proveniência, separação real de treino e avaliação,
ganho de precisão do modelo ou latência do MORPHEUS.

## Tempos por lote válido em milissegundos

Python 3.12.16 em ambiente isolado, quatro pares de aquecimento antes
de cada série, ordem alternada, percentis por posição ordinal superior.
A geração de dados, as referências C e a comparação externa das saídas
ficaram fora da medição. O cenário maior acrescenta 1 024 projeções
sintéticas ADD.B de transporte, sem acrescentar respostas a recalcular.

| Pares | Projeções adicionais | Percurso | P50 | P95 | P99 |
|---:|---:|---|---:|---:|---:|
| 200 | 0 | Separado | 1,928 | 3,627 | 3,969 |
| 200 | 0 | Conjunto | 1,602 | 3,265 | 3,992 |
| 200 | 1 024 | Separado | 6,871 | 10,051 | 12,804 |
| 200 | 1 024 | Conjunto | 3,947 | 6,539 | 9,427 |
| 1 000 | 0 | Separado | 1,679 | 3,853 | 5,621 |
| 1 000 | 0 | Conjunto | 1,397 | 3,123 | 4,504 |
| 1 000 | 1 024 | Separado | 5,342 | 9,678 | 15,389 |
| 1 000 | 1 024 | Conjunto | 3,268 | 6,072 | 8,602 |

Na série inicial o P99 do lote pequeno aumentou 0,58%. Por isso repetiu-se
o ensaio com 1 000 pares. O aumento não se repetiu. As reduções de mediana
nessa série foram 16,8% e 38,8%. Não se garante redução do P99 em cada execução.

## Reprodução

Na pasta deste ensaio, com Bash, Python e C11, executar

```bash
set -e
out=$(mktemp -d)
for key in legacy_field_reference legacy_carry_reference legacy_merge_reference arm64_ubfiz_reference
do
  cc -std=c11 -O2 -Wall -Wextra -Werror "$key.c" -o "$out/$key"
  export "${key^^}=$out/$key"
done
python3 -B -m unittest discover
python3 -B bench_joint_rows.py
python3 -B -c 'import bench_joint_rows as b; print([b.paired(b.fixture(n),1000) for n in (0,1024)])'
```

A variante é opcional. Para reverter basta usar os validadores separados.
Não houve instalação nem alteração de políticas. Antes de usar dados
reais, verificar a compatibilidade das exportações e a cobertura das
origens autorizadas. Não admitir estes exemplos no treino.
