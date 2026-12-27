# Qualificação de identidade de ficheiros em Windows (experimental)

Base: PR #58, commit `eedbbeb66e24e098fc5325b14d255d2eb8c083fa`.

Em Python 3.12.16/Windows x64, a primeira execução de 6 testes de
captura falhou (5/6) na comparação de metadados lstat/fstat do mesmo
ficheiro. Um diagnóstico de 256 ficheiros originais sintéticos no
volume NTFS observou 34 diferenças exclusivamente em `st_ctime_ns`;
222 leituras aceites e 34 rejeitadas. `st_birthtime_ns` coincidiu
nesses pares. Não se alterou o resultado na origem.

A [documentação Python 3.12](https://docs.python.org/3.12/library/os.html#os.stat_result)
desaconselha `st_ctime_ns` em Windows e identifica
`st_birthtime_ns` como o timestamp de criação. O candidato compara
dispositivo, ID não nulo, tamanho, mtime e birthtime em Windows;
rejeita se faltar a identidade ou o timestamp. Em POSIX preserva
ctime e o contrato anterior. Não é uma garantia contra escritores
hostis, reposição de metadados ou perda de energia; é uma guarda
para árvores locais confiáveis e quiescentes com leases cooperativas.

`capture_reports` congela input de leituras no mesmo perfil
autorizado, guarda ausência de report em directórios e impõe limites;
`materialize_snapshot` exige destino novo, preserva bytes e mtime
nanosegundo, e verifica a releitura. É uma cópia privada de staging,
não um snapshot atómico, uma nova rotina ou uma publicação de dados.
O chamador deve possuir os leases existentes, confirmar recursos,
não seguir links/reparse points, respeitar guardas e nunca considerar
uma cópia interrompida concluída.

## Resultados

Leitura dos mesmos 896 ficheiros sintéticos, 7 rondas de 128, ordem
dos braços alternada, em Windows x64/Python 3.12.16, mesmo percurso
`_read_report`. Parent 749/896 (147 falsos bloqueios report_changed),
candidato 896/896, bytes exatos. P50 de 0,34825 a 0,36330 ms e P95 de
0,47570 a 0,53210 ms. Benefício de fiabilidade; não ganho de latência.
Não são métricas de Morpheus nem inferência.

A primeira validação de mutação real da raiz falhou: a informação
de diretório do Windows não bastou para observar uma inserção. O
candidato final fixa a lista limitada de nomes e volta a enumerar no
fim; inclusão/remoção aborta tanto a captura como as leituras de uma
hora e em lote. Não substitui a necessidade de leases e não detecta
mutações transitórias que se desfaçam entre observações.

Repetição final no Windows: parent 682/896 (214 falsos bloqueios),
candidato 896/896, bytes exatos. P50 0,33570 -> 0,35895 ms; P95
0,39100 -> 0,43070 ms. Não é uma melhoria de latência.
Regressões isoladas finais: 119 aprovadas e 1 exclusivamente Windows
saltada no ambiente Linux x86_64; 47 aprovadas e 3 saltadas em 50
testes específicos no Windows (identidade, captura, scans).
O teste Windows inclui 64 ficheiros após utime. As guardas de
identidade, tamanho, mtime e birthtime são comparadas com casos de
mutação de todos os campos, e ausência de identidade.
Nenhum modelo, gate, coordinator ou serviço em produção alterado.
Não inclui registos reais, snapshots, paths privados ou configuração.

Reproduzir `python -B -m unittest discover` e
`python -B bench_windows_report_identity.py /copia/parent/hourly_membership.py`
em pasta de staging própria; o parent deve ser obtido no commit
exato indicado. Nunca executar sobre uma árvore de treino.

