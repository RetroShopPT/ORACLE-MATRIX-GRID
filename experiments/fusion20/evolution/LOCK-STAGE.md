# NEO · diagnóstico de erros de acesso

O ensaio compara duas formas de descrever as mesmas exceções. A referência
simplificada classifica um PermissionError antes da entrada na secção
protegida como busy e uma falha posterior como failed. O candidato identifica
a operação que lançou a exceção e conserva apenas a etapa e os códigos
numéricos disponíveis. Propaga a exceção original ao chamador.

## Reproduzir

Executar no diretório deste ficheiro com Python 3.12.

```sh
python -B -m unittest -v test_lock_stage
python -B bench_lock_stage.py
```

Em Windows, o ensaio cria quatro ficheiros temporários privados. Verifica
a leitura antes de tentar abrir o primeiro para escrita. No segundo,
obtém um lock de um byte e tenta obter o mesmo byte por outro descritor.
Nos dois últimos, tenta substituir um destino aberto. Confirma depois que
as operações passam com a escrita reposta e os descritores fechados.
O teste de substituição depende das regras de partilha do sistema de ficheiros.
Noutros sistemas, o programa injeta exceções e omite o teste nativo.

## Resultados

Em Windows com Python 3.12.16 passaram os seis testes específicos.
Os rótulos distintos antes da entrada passaram de um para dois.

| Situação controlada | errno | winerror | Referência | Candidato |
|---|---:|---:|---|---|
| Abertura para escrita num ficheiro só de leitura | 13 | ausente | busy | open_lock |
| Sobreposição do mesmo byte | 13 | ausente | busy | acquire_byte |
| Substituição com destino aberto | 13 | 5 | failed | publish |

Numa execução independente em Linux passaram 53 testes do conjunto,
com um teste específico de Windows omitido, em modo normal e otimizado.
Este resultado mede a distinção de operações. O efeito sobre a latência
e o número de adiamentos em produção permanece por medir.

A métrica conta os rótulos distintos para as duas falhas anteriores à
entrada. A etapa ajuda a escolher o próximo diagnóstico. Sem observação
do titular, a etapa de aquisição por si só não identifica o concorrente.
Um registo antigo apenas com errno 13 continua inconclusivo. Um código de
acesso negado ao substituir um ficheiro também não identifica uma ACL
específica. Não registar a exceção em texto livre nem nomes de ficheiros.

Exercício de revisão — a abertura falha e a aquisição nem chega a ser
executada. Qual é a etapa a registar?
Deve registar-se a operação que falhou. Se não estiver instrumentada,
conservar o resultado como desconhecido.

O módulo é experimental. Não controla leases, repetição, permissões,
políticas de recuperação ou decisões de agendamento. Não foi ligado ao
worker. Para desfazer a experiência basta retirar estes quatro ficheiros.

## Referências

- [Python 3.12, msvcrt.locking](https://docs.python.org/3.12/library/msvcrt.html#msvcrt.locking)
- [Microsoft CRT, _locking](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/locking?view=msvc-170)
