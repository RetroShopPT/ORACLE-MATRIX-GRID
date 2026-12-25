# OpenFrogNano: origem e declarações de licença do conversor (25-12-2026)

Hipótese única: completar a evidência ao nível da fonte para as dez
declarações de licença pendentes do lock alternativo Windows CPython 3.12
amd64. Não se alterou o lock, a política de clearance ou o modelo.

## Método e resultados

- A referência era o relatório alternativo de 48 wheels, SHA-256
  `3847385529a4ee45dc3ddc84b287a0e815e0d7b077d91850ae103c32d41ad88e`.
  Dez linhas estavam bloqueadas por revisão de licença; a referência
  não continha testemunhos de fonte para estas dez linhas.
- No Windows foram relidos apenas os dez sidecars METADATA; 10/10
  corresponderam ao SHA-256 do pin, sem transferir wheels.
- Os dez tags de lançamento foram resolvidos a commits exatos. Doze
  ficheiros públicos de licença (54 097 bytes) foram obtidos por tag e
  por commit, comparados e verificados pelo Git blob e SHA-256.
  O manifesto conserva os pins, URLs públicos de origem, declarações
  pertinentes, caminhos e hashes. Não contém conversas ou configurações.
- Os seis casos abaixo têm declaração de fonte identificada e associada
  à declaração do sidecar. Os direitos e avisos continuam sujeitos à
  revisão do conteúdo dos artefactos; não há autorização de instalação.

| Pacote | Evidência ao nível da fonte | Estado |
|---|---|---|
| colorama 0.4.6 | BSD-3-Clause, três condições | declaração correspondente |
| jinja2 3.1.6 | BSD-3-Clause | declaração correspondente |
| packaging 26.4 | Apache-2.0 OR BSD-2-Clause; ambos os textos e a opção explícita | declaração correspondente |
| sympy 1.14.0 | BSD-3-Clause principal, avisos adicionais | declaração correspondente |
| tqdm 4.70.2 | MPL-2.0 AND MIT; obrigações por ficheiro | declaração correspondente |
| transformers 5.27.1 | Apache-2.0, declaração legacy | declaração correspondente |
| mpmath 1.3.0 | BSD-3-Clause no commit do repositório atual | URL histórica do sidecar não confirmada pelo conector |
| numpy 2.2.6 | BSD-3-Clause da fonte principal | revisão de componentes do wheel nativo pendente |
| regex 2026.12.23 | Apache-2.0 AND CNRI-Python | revisão de componentes do wheel nativo pendente |
| torch 2.16.0+cpu | BSD-3-Clause da fonte principal; expressão composta no sidecar | revisão do wheel CPU e dos avisos transitivos pendente |

Não se colapsam OR/AND/WITH, nem se interpreta um ficheiro LICENSE da raiz
como licença de todas as dependências. Esta é uma classificação técnica,
não aconselhamento jurídico ou declaração de licença de um binário
inspecionado. As dez pendências mantêm-se no gate de artefactos.
O resultado anterior de OSV (sem correspondências) não foi reconsultado
neste ciclo e não significa ausência de vulnerabilidades.

## Validação reproduzível

Obter os doze ficheiros nos commits exatos de `license-evidence.json`,
guardar como `source-witness/{name}.txt` (bytes UTF-8 originais).
O verificador é deliberadamente offline, não importa pacotes candidatos,
e liga a revisão manual à impressão digital completa do manifesto.
`python -B converter_license_contract.py --lock <relatorio-alternativo-original>`
verifica também o SHA-256 e os pins do relatório. Sem o relatório, valida
os pins projetados no manifesto e assinala essa limitação.
`python -B -m unittest -v test_converter_license_contract.py` verifica
integridade da revisão, pin, fontes alteradas/ausentes, opção dual e
ausência de autorização implícita. Os ensaios que exigem os testemunhos
são omitidos se a pasta não existir; obtê-los antes de validar integralmente.

- Windows: 9/9 testes (0,096 s); relatório original verificado,
  12/12 fontes e 54 097 bytes, verificador 0,006701 s.
- Executor independente: 9/9 testes (0,020 s); verificador 0,001026 s,
  mesmas 12 fontes e classificações, sem o relatório original local.
  Regressões anteriores independentes: 81/84 OK, 3 skips Windows.
- Primeira execução Windows: wrapper PowerShell interrompeu-se ao tratar
  stderr do unittest como NativeCommandError; não foi aceite como resultado.
  Retoma do mesmo staging pelo cmd.exe produziu saída e código zero.

A melhoria é cobertura de evidência (0 -> 10 linhas com texto de fonte,
6 correspondências, 3 revisões nativas e 1 ligação pendente), não precisão
de um modelo ou latência de inferência. Zero wheels/pesos descarregados,
zero instalações, zero execuções do conversor, zero promoções.

Próxima hipótese: resolver a ligação mpmath e delimitar os notices e
proveniência dos três bundles nativos sem executar código upstream.
Não autorizar aquisições/instalações pelos resultados deste verificador.
Só depois de clearance comprovado, qualificar os artefactos e os imports
isolados. Preservar a hipótese de preparação de recomps (AmigaRecompKit/
NEO68K) para o próximo ciclo elegível após a hipótese OpenFrogNano.
