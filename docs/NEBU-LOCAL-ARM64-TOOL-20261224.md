# NEBU: adaptador experimental local-first de ADD/EOR A64

Hipótese: uma interface tipada e limitada pode substituir a conversão de
operandos para texto e a sua interpretação repetida, sem alterar resultados.
Base fixa: `9e53d03c1750401942113e37a2048e200337ff7f` (PR #28).
Sem dependências novas, mudanças de routing ou instalação em produção.

## Contrato

- Um único identificador permitido: `arm64.add_eor_u32`. UTF-8 JSON, envelope
  exato tool/args/cases; 1–256 pares u32, até 16 384 bytes.
- Valida o lote inteiro antes de calcular: rejeita chaves repetidas
  (inclusive equivalentes por escape), valores não inteiros, negativos,
  booleanos, números fora da largura, campos extra e conteúdo não JSON.
- O chamador deve possuir lease autorizado existente; injeta a verificação de
  admissão, checada antes de calcular e antes de devolver. Qualquer negação,
  exceção ou resultado que não seja True impede a devolução.
  Isto não adquire o lease, não oferece fencing/atomicidade distribuída e
  não substitui os gates do coordenador.
- Resultado identificado como determinístico; nenhum prompt, modelo, shell,
  caminho, I/O de rede ou execução arbitrária. Não disponibiliza API remota.
- Não se aplica a outros blocos, registos X, flags, shifts ou memória.

## Evidência e reprodução

Em ambiente isolado Linux x86_64, Python 3.12.16 e GCC 14.2.0:

    cd labs/competency-arm64-block
    python -B -m unittest discover -v
    python -B bench_local_arm64_tool.py

20/20 grupos anteriores e 25/25 após adicionar cinco grupos, incluindo 31
entradas inválidas, cinco negações/erros de admissão e perda de admissão
antes da resposta. O lote inválido tardio não executa caso algum.
50 049 pares sintéticos distintos (49 extremos combinados + 50 000 pseudoaleatórios):
zero divergências contra a referência C independente em ambas as abordagens.
A referência usa soma uint64_t convertida para uint32_t e XOR.
Em x86_64 não é executado o testemunho assembly AArch64 do ficheiro de referência.
Não são dados do holdout privado nem exemplos admitidos em treino; esta
bateria fica reservada à regressão/benchmark.

Microbenchmark: ambas as variantes recebem os mesmos bytes JSON, usam o mesmo
validador e duas verificações de admissão simuladas. A referência construída
chama o antigo solver textual (prompt + interpretação + resultado) para cada
par; a candidata chama diretamente o solver tipado. Não é uma medição de
gateway de produção, rede, serialização da resposta, inferência ou GRID.
12 pares de séries com ordem alternada, 120 amostras por variante/série,
mediana dos P50 e P95 individuais, em microssegundos por lote:

| Pares | Referência P50 | Candidata P50 | Referência P95 | Candidata P95 |
|---:|---:|---:|---:|---:|
| 1 | 6.968 | 5.431 | 8.194 | 6.289 |
| 16 | 46.389 | 24.189 | 77.296 | 30.864 |
| 256 | 713.479 | 324.490 | 2407.790 | 914.763 |

P50: redução de 22,1%, 47,9% e 54,5%, respetivamente; P95 volátil em
ambiente partilhado. Não extrapolar para latência end-to-end.
As duas abordagens são determinísticas e têm a mesma precisão nesta bateria.
Nenhum ganho de pesos demonstrado. Nenhuma qualificação nativa Windows/Mac,
integração no NEBU ou despacho pelo GRID é demonstrada por este ensaio.

## Conhecimento verificável

Para ADD W0,W0,W1; EOR W0,W0,W1, a primeira operação reduz a soma módulo
2^32, a segunda faz XOR com o segundo operando. Exemplo crítico:
FFFFFFFF + 2 → 1; 1 XOR 2 → 3. O carry da soma não é um bit extra do
resultado W0. Um número textual, float, booleano ou extensão do esquema
não deve ser interpretado como operando válido.

Referências Arm (ADD e EOR, variantes W e sem deslocamento):
- https://support.arm.com/documentation/100076/0100/A64-Instruction-Set-Reference/A64-General-Instructions/ADD--shifted-register-?lang=en
- https://support.arm.com/documentation/100076/0100/A64-Instruction-Set-Reference/A64-General-Instructions/EOR--shifted-register-?lang=en

Próximo passo: repetir em nó elegível sob lease, validar associação com o
adapter/worker autorizado e medir o percurso completo antes de propor
integração. Executar testemunho ARM64 nativo quando elegível. Rollback do
experimento: não integrar ou retirar estes ficheiros da branch; nenhum
estado ativo foi alterado. Nenhuma promoção, treino ou alteração de versão.
