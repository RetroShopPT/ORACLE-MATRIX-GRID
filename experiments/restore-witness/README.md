# MATRIX GRID – ensaio de restauro de estado, 23/12/2026

**Hipótese:** confirmar o SHA-256 do arquivo transferido não demonstra que o backup contém o inventário esperado, estado transacional completo, ou que o restauro permite retomar uma tarefa sem duplicação.

Experiência independente, exclusivamente sintética, com Python 3.12.16 x86_64 e SQLite 3.55.0. Sem acesso a backups reais, credenciais, modelos, bases privadas ou filas activas. Não é um restaurador de produção; não instalar nem adicionar ao agendador.

## Reproduzir
Nesta pasta:
```sh
python -B -m unittest -v
python -B benchmark_restore.py
```

A referência é a verificação do hash exterior, **não** uma reprodução de um bug do coordenador. O candidato mantém essa verificação e exige um manifesto independente de nomes, tamanhos e SHA-256 por ficheiro. Valida inteiramente os conteúdos antes de escrever numa pasta temporária privada, não executa nada e elimina a pasta em caso de conclusão ou excepção normal. Rejeita links, ficheiros especiais, nomes não portáveis, colisões, duplicações, membros inesperados, dados alterados e expansão superior a 8 MiB. A limitação deliberada a arquivos pequenos e nomes ASCII evita generalizar a experiência para restauros reais. Não é uma sandbox contra arquivos arbitrários, nem uma garantia de limpeza após crash do processo.

## Evidência independente
- 14 variantes negativas com hash exterior correcto: referência aceita 14/14; candidato rejeita 14/14 sem expor árvore restaurada. Caso válido preservado, interrupção simulada limpa a pasta. Hash exterior errado, manifesto conflituoso e expansão excessiva rejeitados.
- SQLite em modo WAL, com alterações confirmadas ainda no WAL: cópia apenas do ficheiro principal falha a verificação lógica. A cópia consistente via SQLite backup recupera 3/3 linhas do instante da cópia, sem alterações posteriores; `integrity_check` devolve ok. A retoma sintética de uma tarefa pendente altera uma linha na primeira execução e zero na segunda. Isto não prova idempotência de efeitos externos nem recuperação do scheduler real.
- 6/6 grupos de testes, incluindo 14 subcasos negativos, passaram (0,179 s numa execução).
- 50 pares alternados, mesmo arquivo válido de 150 bytes: hash exterior P50/P95 0,0650/0,0986 ms; ensaio completo 0,8810/1,6472 ms. Repetição pelo script publicado: 0,0491/0,2417 ms versus 0,7087/2,2192 ms. O custo adicional corresponde a verificação e escrita/leitura de dados que a referência não faz. Não é ganho de latência nem medida end-to-end do GRID.

## Reprodução Windows independente (23/12/2026)

Mesmos três ficheiros Python do commit `c280719102f9212ca5d783c7faf63a04e652b75c`, byte a byte; Python 3.12.16 e SQLite 3.55.0. Ensaio descartável sob os leases existentes, sem instalação.

- 6/6 grupos, 0,451 s. Os mesmos 14 casos negativos foram rejeitados (0/14 rejeitados por hash exterior isolado).
- SQLite WAL: a cópia simples não preservou o estado lógico esperado; backup consistente recuperou 3/3 linhas, e a operação de retoma alterou 1 e depois 0 linhas.
- Mesmo arquivo válido de 150 bytes, 50 pares alternados: P50/P95 do hash exterior 2,2580/3,7742 ms; ensaio completo 8,5596/9,6142 ms. Os percursos fazem trabalho diferente; não é uma aceleração nem latência do Morpheus. Não comparar as latências entre máquinas como ganho de GRID.
- O ensaio não leu os backups reais, não executou serviços restaurados, não alterou a política do coordenador e não simulou um reinício físico.

## Referências técnicas
- Python 3.12 tarfile: https://docs.python.org/3.12/library/tarfile.html
- Python 3.12 sqlite3 backup: https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup

## Próximo gate
Reprodução sintética no Windows concluída. Validar também ARM64 nativo quando existir lease autorizado; para um backup real, definir inventário independente, cobertura e limites adequados, classificação de conteúdo e destino descartável; verificar recuperação sem chaves/identidades duplicadas e sem iniciar serviços. Não foi restaurado nenhum backup privado, não houve reinício físico, instalação, promoção, treino, alteração de routing ou de política. Não alimentar a avaliação do NEO com estes casos de regressão.
