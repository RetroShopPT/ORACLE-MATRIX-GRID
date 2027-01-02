# Diagnóstico de tempos excedidos em ciclos assíncronos

A indicação TimeoutError, por si só, não identifica a etapa interrompida.
StageTrace conta tempo decorrido em memória com um relógio monotónico.
O chamador assinala a etapa antes da operação e acrescenta snapshot() ao
resultado de falha. Não há ficheiros, serviços ou novas tentativas neste módulo.

```python
trace = StageTrace()
try:
    trace.enter("fetch")
    message = await read_message()
    trace.enter("commit")
    await save(message)
except TimeoutError as exc:
    report = dict(status="failed", error=type(exc).__name__)
    report.update(trace.snapshot())
```

As etapas são fixas. Os tempos são cumulativos por etapa e truncados
separadamente para milissegundos. A última etapa assinalada pode incluir
a espera pela limpeza após cancelamento. Não prova a causa nem distingue
sozinha o limite global do limite interno. Manter as proteções, prazos e
propagação de cancelamentos do chamador.

## Comparação de 30 de dezembro de 2026

No mesmo percurso asyncio, a referência conservava a classe do erro mas
não identificava nenhuma das dez etapas interrompidas. Com os marcadores
foram identificadas 10/10, mantendo as dez falhas. Um teste adicional
forçou cancelamento pelo prazo externo durante a leitura. A resposta de
sucesso e o cancelamento externo preservaram o comportamento anterior.

Em Python 3.12.16, Linux, 31 rondas alternadas após aquecimento,
a mediana e o P95 por lote de dez falhas passaram de 0,058 e 0,158 ms
para 0,087 e 0,245 ms. É custo de diagnóstico num ensaio sintético.
Não há medição de ganho de serviço, inferência ou transporte.

Reproduzir na pasta deste módulo com `python3 -B -m unittest test_stage_trace`
e `python3 -B bench_stage_trace.py`. Nenhum teste inicia um broker.

## Interrupção do arquivo

O teste test_stage_archive.py cria uma base descartável de 48 linhas,
interrompe o próprio processo de teste antes do commit e observa o
código SQLite 776 na tentativa de leitura. Só a abertura normal da base
descartável permite a recuperação pelo SQLite. A verificação de integridade
passou, as 48 linhas originais permaneceram e nenhuma alteração pendente
foi confirmada. O teste não acede ao arquivo real e não prova recuperação
de uma transação que envolva várias bases. Não remover diários.

Referência [SQLite, resultado 776](https://www.sqlite.org/rescode.html#readonly_rollback).
