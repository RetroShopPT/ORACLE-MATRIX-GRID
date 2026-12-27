# Qualificação de identidade em retoma de publicação imutável

**Hipótese única:** ler bytes esperados de um descritor antigo não é
suficiente para adotar o nome atual de um artefacto imutável. A referência
PR #52 (commit `2b9b91a21def5a53a40bdf526f263598e6d07952`, o módulo
`hourly_bundle.py` vem da PR #50) verifica o tipo do nome antes de abrir,
mas não compara a identidade do ficheiro aberto com o nome após leitura.
Pode aceitar uma substituição observada durante a adoção e criar os
artefactos posteriores com a cadeia já inconsistente. Também não rejeita
explicitamente o indicador Windows de reparse point em ficheiros e
diretórios.

## Evidência e candidato

O testemunho usa apenas dados sintéticos e uma árvore temporária local.
Reproduz uma substituição real POSIX de um ficheiro após abrir o descritor
para a segunda leitura (adoção), conservando tamanho e bytes originais no
descritor antigo; o nome passa a conter bytes diferentes. A referência
adota o feedback e cria os dois artefactos seguintes. O candidato
interrompe com Conflict, preservando o ficheiro conflitual e o plano, sem
criar audit nem hora. Outras sete provas simulam apenas o atributo de
reparse em stat normal, sem alegar que se criou uma junction NTFS.

A alteração é no módulo experimental de retoma existente, não na política
do coordenador. Valida tipo/atributos de root, diretórios do plano e da
hora; valida ficheiros regulares com identidade disponível, tamanho
preliminar e flags de abertura NOFOLLOW/NONBLOCK onde suportadas.
Compara dispositivo, inode, tamanho e mtime_ns entre lstat, fstat antes e
depois da leitura e lstat final. Divergência observada, desaparecimento ou
erro de I/O durante a leitura impedem a adoção. Não lê um ficheiro acima
do orçamento conhecido e mantém comparação exata dos bytes.

Não compara ctime/nlink: a remoção cooperativa do alias .pending altera
metadados do inode sem alterar o conteúdo. A prova real de remoção do
alias confirma que não introduz conflito nesse caso. Isto não garante
integridade contra escritor hostil, mutações que repõem todos os
metadados ou substituição depois do último stat; não acompanha todos os
ancestrais do caminho, não é uma transação entre artefactos nem entre
horas. O lease e a árvore local, confiável e quiescente continuam
necessários. O leitor deve continuar a verificar a cadeia de hashes e o
processo não pode fingir que uma hora foi recuperada se houver conflito.

Referência API: [Python os.stat/lstat/fstat](https://docs.python.org/3/library/os.html#os.stat)
e [atributos stat Windows](https://docs.python.org/3/library/stat.html).
A disponibilidade/consistência da identidade de ficheiro e a rejeição
real dos reparse points no NTFS alvo têm de ser qualificadas; a falta
dessa identidade faz falhar em segurança. Não substituir por leitura
sem validação para ultrapassar um eventual bloqueio.

## Medições

Linux x86_64 independente, Python 3.12.16; não é um nó GRID, não se usou
produção. Baseline de 7 rondas antes de editar. 41 rondas alternadas no
mesmo percurso `resume_bundle`, cada ronda com árvore sintética nova e
os mesmos bytes de plano, feedback, audit e hora. A preparação fica
fora da janela medida. Latência de parede no mesmo processo, P95
nearest rank; inclui validação e, na retoma parcial, publicação e fsync.

| Resultado | Referência | Candidato |
|---|---:|---:|
| Substituição POSIX durante adoção: aceitação incorreta | 1 | 0 |
| Artefactos posteriores criados nesse caso | 2 | 0 |
| Atributos reparse simulados aceites | 7/7 | 0/7 |
| Retoma parcial: bytes exatos e preexistentes preservados | 41/41 | 41/41 |
| Retoma parcial: P50 / P95 (ms) | 3,290 / 6,755 | 3,424 / 6,243 |
| Retoma completa: bytes exatos e preexistentes preservados | 41/41 | 41/41 |
| Retoma completa: P50 / P95 (ms) | 3,291 / 5,195 | 3,366 / 6,407 |

**Correção de fiabilidade**, não ganho de latência: +0,134 ms P50
parcial, +0,075 ms P50 completa e +1,212 ms P95 completa nesta fixture;
a variabilidade de I/O não permite atribuir melhoria ao P95 parcial.
74/74 testes finais (65 parentais, 9 novos), mais 12 repetições da
prova parental de corrida de escritores (mesmo plano e planos
conflituantes, 24 grupos), todas aprovadas. As primeiras invocações da
suite tiveram erros de importação por dependências ausentes na cópia
isolada; repostas as dependências parentais, a suite integral concluiu
sem falhas. Não são testes distintos as repetições. Os 7 reparse cases
são subcasos sintéticos, não 7 junctions reais.

Os módulos de seleção hora única e multi-hora e a publicação
write-once permanecem byte-idênticos. Não alterar a entrada original
nem as fronteiras de publicação. O recibo contém agregados técnicos
sintéticos, não logs/dados de operação.

## Reprodução

Na pasta `result_publication` da árvore experimental:

```sh
git show 2b9b91a21def5a53a40bdf526f263598e6d07952:labs/competency-v45-transfer/result_publication/hourly_bundle.py > /tmp/neo-hourly-bundle-baseline.py
python -B bench_replay_identity.py --baseline /tmp/neo-hourly-bundle-baseline.py --candidate hourly_bundle.py --rounds 41
python -B -m unittest -v test_hourly_batch test_hourly_membership test_hourly_bundle test_publication test_replay_identity
```

O benchmark verifica SHA-256 da referência. O testemunho de substituição
de ficheiro aberto é específico de POSIX; em Windows a prova pode não
ser possível pelo modo de partilha da abertura. Segue teste real em
staging NTFS com lease, incluindo diretórios reparse de teste autorizados
e identidade dos handles; se a plataforma recusar operações, registar
esse resultado sem desativar guardas. Após isso avaliar driver real e
publicar exclusivamente horas ausentes, ordenadas, nunca sobrescrever.
Nenhuma versão/modelo alterado, treino ou promoção; não instalado, não
executado no Windows, não fundir automaticamente. Rollback do
experimento: regressar ao módulo byte-idêntico à PR #52 na árvore
isolada; não tocar nos artefactos já publicados.
