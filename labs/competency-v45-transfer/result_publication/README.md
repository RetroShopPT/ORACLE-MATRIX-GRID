# Publicação de resultados resistente à interrupção do processo

## Hipótese única

A gravação de um resultado experimental novo diretamente com criação
exclusiva, escrita, flush e fsync preserva o histórico contra overwrite,
mas expõe imediatamente o nome final. Se o processo terminar antes de
completar a escrita, o ficheiro vazio/truncado bloqueia uma nova tentativa.

A proposta mantém a criação exclusiva: escreve primeiro num ficheiro
temporário único no mesmo diretório, sincroniza o conteúdo, fecha e cria
o nome final mediante hard link sem substituição. Sem suporte, falha
fechada, não faz copy/replace. Não reutiliza nem apaga temporários de
outro processo. Leitores devem ignorar *.pending. O nome final existente
é respeitado mesmo se estiver corrompido (reparação manual separada).
Nenhuma alteração a gates, leases, scheduler, treino ou modelos.

[Documentação NTFS](https://learn.microsoft.com/en-us/windows/win32/fileio/hard-links-and-junctions):
os dois nomes referem o mesmo conteúdo; o temporário residual deve ser
apenas desligado (unlink), nunca editado. O contrato pressupõe diretório
local confiável, escritores cooperantes e ausência de adulteração.

## Medição — 26/12/2026

Python 3.12.16 em Windows/NTFS local e Linux x86-64 independente.
Payload original e sintético de 32 826 bytes, 4 repetições em cada
ponto de interrupção (antes de escrever e após prefixo sincronizado).
Processos filhos terminam abruptamente com os._exit; mesma intervenção
por variante, sem simular reinício do computador. Repetição com nome
idêntico e conteúdo alternativo, sem limpar previamente a saída defeituosa.

| Métrica (por ambiente) | Direto exclusivo | Candidato |
|---|---:|---:|
| Nomes finais corrompidos | 8/8 | 0/8 |
| Retomas permitidas sem modificar saída anterior | 0/8 | 8/8 |
| Escritas completas com conteúdo byte-idêntico | 32/32 | 32/32 |
| P50 publicação Windows (ms) | 32,516 | 32,882 |
| P95 publicação Windows (ms) | 40,195 | 47,953 |
| P50 publicação Linux independente (ms) | 4,075 | 6,076 |
| P95 publicação Linux independente (ms) | 12,046 | 15,126 |

9/9 testes nos dois ambientes, incluindo erro de escrita, falta de
suporte a link, orçamento, JSON inválido, colisão, dois escritores em
concorrência, saída antiga inválida, saída após sincronização sem
publicação, saída completa após criação do link e falha de limpeza.
O último caso assinala a limpeza pendente sem transformar uma publicação
bem-sucedida numa falha. Os oito temporários das interrupções são
esperados, mantidos até ao fim das fixtures; a pasta sintética é depois
limpa pelo respetivo proprietário.

O pequeno custo de publicação medido é aceite para o ensaio de
fiabilidade, não se demonstra aceleração nem latência Morpheus.
Cada par de escritas alterna a ordem; percentis por ambiente, amostra
pequena, sujeito a cache e atividade do sistema. Não comparar
hardware/OS para inferir ganhos de velocidade.

## Reprodução / limites

Com Python 3.11+ e diretório local isolado num volume que suporte hard
links, sem rede, dependências externas, dados reais ou credenciais:

    python -B -m unittest -v test_publication
    python -B bench_publication.py /path/to/isolated-existing-directory

O script de benchmark cria e limpa apenas diretórios temporários próprios.
O payload é validado antes da criação de nomes. O limite de bytes é
sobre o JSON serializado; não é sandbox para entradas arbitrariamente
grandes/desconfiadas.

Não testado desligamento elétrico, reboot real, persistência de metadados
do diretório (não garantida por fsync do ficheiro), SMB/network FS,
restauro bare-metal, ou commit atómico de vários ficheiros. Temporários
abandonados exigem tratamento separado, nunca reutilização automática.
Uma saída final completa depois de crash pode ser considerada existente,
mas só com validação independente dos hashes/esquema pelo chamador.
Não altera avaliação, treino ou política de retry do V45. Não copiar
resultados parciais entre tentativas, nem inferir aprendizagem.

Rollback: manter o método anterior no chamador; este módulo é opt-in
experimental e não modifica nenhum ficheiro final já publicado.
