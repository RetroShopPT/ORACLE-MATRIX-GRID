# NEO — retoma a partir de prova agregada independente

Uma execução anterior pode ter publicado um recibo agregado válido, sem
pins individuais. Não se fabricam evidências retroativas. O chamador
valida os bytes desse recibo contra o seu SHA-256 independente e extrai
contagem, tip e âmbito do manifesto. A primeira prova individual nova
referencia o hash desse recibo; a sequência começa em count+1. A validação
do journal completo, do manifesto, do tip e do chunk ancorado mantém-se.
A diretoria de autoridade tem de ser confiada, separada e explicitamente
selecionada pelo chamador. Não se adota sufixo sem prova, não se reparam
nem se removem ficheiros.

## Correção de metadados Windows

Em Windows/Python 3.12.16, a leitura de um prefixo legítimo falhou antes
de executar a continuação. O teste de metadados demonstrou que a vista
por caminho e a do descritor diferiam em st_ctime_ns, apesar de ambas
se manterem estáveis; dispositivo, inode, tamanho e mtime coincidiam.
A comparação cruzada no Windows mantém os quatro campos comuns;
a comparação antes/depois em cada vista mantém os cinco campos,
incluindo ctime. POSIX mantém a igualdade estrita entre vistas. Os hashes
de conteúdo independentes, limites, verificações de tipos e reparse
points continuam obrigatórios. Isto não constitui uma defesa contra
escritores hostis; a utilização continua condicionada aos leases.

## Evidência

- Linux x86_64 isolado: 109 testes do laboratório + 9 da publicação
  exclusiva = 118 aprovados; 15 novos da âncora e 7 de identidade,
  incluindo recusas de mudança de cada campo e dois processos interrompidos.
- Windows x64, mesmo conjunto de cinco pequenos ficheiros de checkpoint
  previamente fixados por SHA-256: leitura estável original 0/5
  (todas recusadas como alteradas), corrigida 5/5, hashes iguais.
  O prefixo e a autoridade vazia permaneceram intactos.
- A leitura simples corrigida não equivale a uma retoma integral.
  A continuação real anterior foi interrompida sem novo chunk ou pin.
  Não se afirma ganho de latência, precisão de modelo, treino,
  clearance dos dados, prontidão após reboot nem integração.
- Próximo passo: com os dois leases e recursos, requalificar o prefixo
  existente com os pins do recibo original, publicar exclusivamente o
  próximo checkpoint e a prova associada, reler, comparar com a referência
  e retomar sem duplicação. Nunca alterar modelos, gates ou produção.

Reprodução isolada: executar `python -m unittest discover` e
`python -m unittest discover -s result_publication` nesta diretoria.
