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

## Referências técnicas
- Python 3.12 tarfile: https://docs.python.org/3.12/library/tarfile.html
- Python 3.12 sqlite3 backup: https://docs.python.org/3.12/library/sqlite3.html#sqlite3.Connection.backup

## Próximo gate
Repetir no Windows em ambiente isolado, com lease e capacidade. Para um backup real, definir inventário independente, cobertura e limites adequados, classificação de conteúdo e destino descartável; verificar recuperação sem chaves/identidades duplicadas e sem iniciar serviços. Não foi restaurado nenhum backup privado, não houve reinício físico, instalação, promoção, treino, alteração de routing ou de política. Não alimentar a avaliação do NEO com estes casos de regressão.
