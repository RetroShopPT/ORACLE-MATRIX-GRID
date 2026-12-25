# OpenFrogNano: contrato do mapeamento local de bytes (25-12-2026)

Hipótese: qualificar o caminho mínimo de leitura de tensores do conversor
textual llama.cpp b13368 perante a alteração do pin Torch 2.11.0+cpu
para 2.16.0+cpu e rejeitar metadados de mapeamento inválidos antes de
criar um memmap. Não instalar Torch ou começar a conversão para demonstrar
algo que ainda não está liberado.

## Testemunho de fonte

Comparam-se os commits oficiais do PyTorch
`70d99e998b4955e0049d13a98d77ae1b14db1f45` e
`27e20e8715c941909a0fabc8d9efb408936a04b1`. O caminho de conversão
fixado em `7b923e60af99239b876f33c192b736623ab573cf`, classe
`LazyTorchTensor.from_local_tensor`, materializa bytes de um memmap,
faz `torch.from_numpy`, reinterpreta dtype e ajusta shape. O leitor
usa offsets relativos ao início do payload. A especificação safetensors
na revisão `079781fd0dc455ba0fe851e2b4507c33d0c0d407` descreve
offsets relativos, cobertura integral, little-endian e tensores escalares/vazios.

12 blobs públicos, 517 558 bytes, todos verificados por identidade Git
no executor independente; análise local após aquisição 0,010662 s.
Dois de oito excertos selecionados são idênticos; os restantes seis
coincidem após **substituições explícitas e limitadas**, nunca uma
normalização genérica de C++:

- corpo `view_dtype` e mapeamento ATen→NumPy idênticos;
- os dois auxiliares de strides substituem o contador por
  `c10::irange(ndim - 1)`, cuja definição pinada usa intervalo
  semiaberto; condição de dimensão e aritmética preservadas no excerto;
- nome de argumento não utilizado removido/comentado no deleter e binding;
- dois caminhos de erro Python usam `TORCH_CHECK_PYTHON`, cuja definição
  mantém o lançamento de `python_error` quando falha a condição.

Isto é testemunho estático dos excertos, não prova ABI, dispatch gerado,
dtype efetivo, vida útil de buffers, segurança de wheel, kernel ou
equivalência em runtime. A tentativa de adquirir fontes diretamente no
Windows retornou HTTP 429; não se repetiu esse acesso. A evidência de
fonte foi obtida pelo conector GitHub e verificada em ambiente independente;
o Windows correu a matriz sintética real com os mesmos hashes de código.

## Guard experimental e resultados

`guard_header` inspeciona metadados (UTF-8, chaves únicas, esquema,
dtype listado, dimensões, overflow, largura, offsets e partição exata
do payload), sem mapear bytes. Exige tamanho proveniente de handle
verificado e não substitui os guards de identidade/ownership já existentes.
O percurso escolhido limita-se a tensores não vazios e byte-addressable
do leitor pinado: tensores vazios são válidos no formato, mas exigem
um teste/ramo próprio e são rejeitados conservadoramente aqui. Formato
sub-byte/futuro e outros dtype ficam fora de âmbito. Não promove modelos,
não admite datasets, não instala dependências.

O baseline sintético reproduz a sequência parse → memmap → view opaco →
reshape com NumPy, não executa código do conversor nem Torch. A alternativa
aplica o guard e depois exatamente o mesmo percurso. 13 larguras/dtypes
declarados, 17 variantes cada, 221 casos: 52 válidos e 169 fora do contrato
local. Bytes dos válidos confirmados também por slicing de Python:
104 tensores, SHA256
`6b71ef07f235bc36988c0f7f952d1c71ee0e241c377e69ebc766ff291a9692bd`.

| Evidência | Baseline | Candidato |
|---|---:|---:|
| Decisões certas (Windows e independente) | 91/221 | 221/221 |
| Aceitações incorretas | 130 | 0 |
| Bytes distintos nos válidos | 0 | 0 |
| Tempo matriz mista Windows (NumPy 2.5.5) | 0,665900 s | 0,085874 s |
| Tempo matriz mista independente (NumPy 2.3.5) | 0,043360 s | 0,017351 s |

A redução de tempo na mistura de inputs inválidos reflete rejeição antes
do I/O; não é speedup da conversão válida, não compara hardware e não
mede latência Morpheus. Os 130 casos incluem offsets no cabeçalho,
sobreposição, buracos, chaves duplicadas, dimensão inferida, metadados
inadequados e percurso de tensor vazio não qualificado.

Testes: 10/10 Windows (2,256 s) e 10/10 independente (0,234 s).
Regressões anteriores independentes: 81/84 aprovadas, 3 skips
nativos Windows, e 11/11 do contrato de tokenizer anterior.
A matriz confirmou a mesma impressão digital dos bytes em ambos.
Sem dados privados ou pesos de modelos.

## Próxima prioridade

Não declarar compatibilidade Torch: ainda exige confirmação de
artefactos/autoria/licença, ABI NumPy e comparação de dtype, byte views,
meta tensor, reshapes, forwards de lazy tensor e outputs GGUF em venv
isolado autorizado. O desvio direto protobuf e as 10 pendências de
licença dos transitivos continuam por resolver. Nenhuma instalação ou
alteração em produção. Usar os mesmos guards de lease e prioridade
interativa antes de qualquer ensaio com modelo.
