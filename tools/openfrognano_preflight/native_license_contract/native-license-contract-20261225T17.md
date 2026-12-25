# OpenFrogNano: contrato de notices nativos, 25-12-2026

Hipótese única: verificar as quatro pendências ao nível da fonte
do relatório `license_contract` anterior (mpmath, NumPy, regex e
PyTorch CPU), sem executar código upstream nem obter wheels/pesos.
O relatório alternativo de referência mantém o mesmo SHA-256
`3847385529a4ee45dc3ddc84b287a0e815e0d7b077d91850ae103c32d41ad88e`.
Referência: zero comparações completas de contratos nativos, uma
ligação histórica mpmath não confirmada.

## Resultados

- A consulta GitHub por `fredrik-johansson/mpmath` e
  `mpmath/mpmath` devolveu o ID estável **2934512**, nome canónico
  `mpmath/mpmath` em ambos os casos. Reutiliza-se o commit de 1.3.0
  b5c04506ef0cd4a1f1213f8389ee21c9c3551582 e a licença já verificada.
  Isto resolve a identidade do repositório, não a origem dos bytes do wheel.
- NumPy 2.2.6 cp312 win_amd64: o campo legacy License do sidecar
  contém o texto completo correspondente à concatenação (normalizando
  whitespace de header) da licença da raiz, LICENSES_bundled.txt e
  tools/wheels/LICENSE_win32.txt. O script de pré-build fixado confirma
  a anexação; o pyproject seleciona repair_windows.sh, que usa
  delvewheel com a biblioteca OpenBLAS. Nove nomes de notices
  identificados: lapack-lite, dragon4, libdivide, Meson, spin, tempita,
  OpenBLAS, LAPACK e runtime GCC. Os três primeiros e últimos três
  incluem componentes distintos; os notices também incluem fontes
  de build. Não interpretar cada nome como DLL fisicamente presente.
  O aviso GCC declara GPL-3.0-with-GCC-exception; preservar a exceção,
  direitos e avisos, não simplificar a licença para apenas BSD.
- regex 2026.12.23 cp312 win_amd64: expressão
  Apache-2.0 AND CNRI-Python e um License-File correspondem exatamente
  ao pyproject do commit; AST de setup.py confirma duas fontes de C
  para a extensão, sem executar setuptools.
- PyTorch 2.16.0+cpu: expressão composta e os **62** caminhos
  License-File (sem duplicados) correspondem exatamente ao pyproject
  do commit. A lista inclui avisos de terceiros e referências a
  submódulos; não confirma a existência ou conteúdo efetivo desses
  ficheiros no wheel, versão dos componentes, build CPU ou segurança
  dos binários. A expressão conserva AND e WITH.

Três sidecars originais: 133 273 bytes, SHA-256 coincidente com os pins.
Treze fontes públicas (incluindo quatro testemunhos de licença já
verificados): 110 940 bytes, SHA-256 e Git blob validados. O verificador
offline compara o texto completo NumPy (whitespace normalizado), as
expressões e conjuntos de ficheiros declarados regex/PyTorch, os pins
e o ID do repositório mpmath registado na consulta. São 3/3 contratos
nativos de declaração completos vs 0/3 anteriormente; o vínculo de
repositório passa de pendente a confirmado. Não são quatro clearances
de artefactos, nem ganhos de precisão do modelo.

## Reproduzir

Obter os ficheiros públicos nos commits/caminhos de
`native-evidence.json` e guardá-los com o nome de testemunho
`source-witness/{name}.txt`. Obter exclusivamente os sidecars do
lock alternativo (sufixo .metadata, não o wheel), guardá-los como
`sidecars/{numpy,regex,torch}.metadata`. Os hashes estão fixados no
manifesto. Verificação com Python >=3.11, só biblioteca standard:

```sh
python -B native_license_contract.py --lock <relatorio-alternativo-original>
python -B -m unittest -v test_native_license_contract.py
```

Sem --lock, valida os pins projetados e não o relatório original.
Sem testemunhos, o teste integrado é omitido; restantes regressões
sintéticas continuam executáveis. Nenhum script da fonte é importado.

- Windows: 12/12 testes (0,110 s); verificador 0,025854 s;
  relatório original e todos os testemunhos confirmados.
- Executor independente: 12/12 testes (0,038 s), verificador 0,058907 s,
  mesma evidência, pins projetados, sem relatório original local.
- Regressões anteriores independentes: 81/84 aprovadas, 3 skips Windows.
  Os tempos medem apenas a validação de evidência, não latência Morpheus.

## Decisão

Encerrar a qualificação estática desta hipótese; evitar repetir a
mesma inspeção. Permanecem pendentes os conteúdos/binários dos
artefactos, inventário/avisos efetivamente incluídos, proveniência
do build, integridade e imports do runtime. A lista declarada de
ficheiros não autoriza aquisição nem execução; zero clearance de
artefactos, zero instalações, zero inferência, nenhum gate alterado.
A revisão OSV anterior não foi refeita. As condições de licença
são classificações técnicas, não parecer jurídico.

A próxima passagem útil do OpenFrogNano é uma inspeção segregada
de artefactos pinados (só quando o gate existente a autorizar);
verificar hash e estrutura antes de instalação, reconciliar
METADATA/licenças/RECORD/componentes nativos, resolver avisos e
proveniência, depois ensaio sem rede/credenciais e com lease.
Se o gate impedir a aquisição necessária para essa prova, manter
OpenFrogNano bloqueado; não renovar indefinidamente análise
estática. Dar seguimento à competência recomps NEO68K/AmigaRecompKit
em trabalho independente e ao backlog de candidatos GGUF diretos,
sem promoção, merge ou alteração de produção.
