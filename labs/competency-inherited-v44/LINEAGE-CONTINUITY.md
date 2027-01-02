# Continuidade da linhagem M68K na preparação da avaliação

## Falha reproduzida em 29 de dezembro de 2026

Na revisão `8597b4695a1f1543bbd75a50959e99f11864ee53`, a lista de
exclusões e a auditoria de sobreposição confiavam na sequência recebida
depois da verificação inicial. Cada relatório presente podia ter a
impressão correta mesmo quando faltava um ascendente inteiro.

No exemplo sintético, a geração final volta a usar no teste um operando
de treino da terceira geração. Se o registo intermédio desaparecer entre
a verificação e a leitura, a contagem de linhas a excluir passa de 500
para 400. As apresentações de treino passam de 400 para 320 e o número
de coincidências por operando desce de uma para zero. Assim, perder
evidência podia dar a aparência de uma avaliação independente.

## Correção experimental

Os dois percursos leem primeiro os relatórios fixados, do candidato até
à raiz, e conferem os extremos, as referências ao ascendente seguinte,
os identificadores dos lotes e as impressões declaradas. O exemplo
falha na ligação de índice 1, contando a partir de zero. Só depois de
validar a sequência completa se chama o gerador. As exclusões mantêm
a ordem original e a auditoria percorre os mesmos relatórios no sentido
inverso. A verificação evita uma segunda leitura dos relatórios por
percurso. Um diagnóstico com o estado trocado continua a ser rejeitado.

O chamador deve repetir a verificação de origem com a revisão, o candidato
e a avaliação independente da raiz previamente fixados. A função
`checked_reports` pressupõe esse resultado de confiança. Não autentica
uma sequência inteiramente substituída, não volta a ler pesos e não
autoriza uma avaliação. Uma raiz declarada nova continua a precisar de
uma avaliação independente correspondente.

## Resultados

Foram usadas as 30 subsequências próprias não vazias e as 119 permutações
não triviais de cinco gerações. Os dois percursos receberam os mesmos
149 casos.

| Sequências inválidas rejeitadas | Referência | Correção |
| --- | ---: | ---: |
| Exclusões | 0/149 | 149/149 |
| Auditoria de sobreposição | 5/149 | 149/149 |

Nenhuma das 149 sequências inválidas chegou ao gerador após a correção.
O controlo válido de cinco gerações manteve 500 linhas, 499 chaves e
uma coincidência. Os testes incluem ainda os âmbitos v42 e v44, raízes
explícitas e antigas, cadeias de 10 e 32 gerações e a separação entre
diagnóstico e avaliação. A bateria completa passou de 166 para 174
testes aprovados em Linux x86-64, Python 3.12.16 e GCC 14.2.0.

Numa cadeia válida de dez gerações, os dois percursos em conjunto deram
resultados idênticos. Em processos separados, 100 medições por versão
deram medianas de 8,49 e 7,22 ms e P95 de 13,19 e 13,93 ms. Alternando
as versões nos mesmos ficheiros, 150 medições por versão deram medianas
de 6,89 e 6,32 ms e P95 de 15,03 e 11,44 ms. O P95 variou em sentidos
opostos. O benefício demonstrado é a deteção de falhas de continuidade.
Os tempos dizem respeito à auditoria sintética. Não foi medida a
latência de inferência nem a precisão do modelo.

## Reprodução

Na pasta deste laboratório, executar com Python 3.12.

```sh
python3 -B -m unittest -v test_lineage_continuity
```

Para comparar, usar o mesmo ficheiro de teste em duas cópias isoladas,
uma com os módulos da referência e outra com os módulos revistos.
Executar em cada cópia o seguinte ensaio sem dados reais.

```sh
python3 -B - <<'PY'
from test_lineage_continuity import Continuity, disruptions, audit_history, verified_exclusions
case = Continuity()
case.setUp()
try:
    for fn in (verified_exclusions, audit_history):
        rejected = generated = 0
        for seq in disruptions(case.receipt["chain"]):
            case.calls.clear()
            try:
                case.consume(fn, dict(case.receipt, chain=seq))
            except ValueError:
                rejected += 1
            generated += bool(case.calls)
        print(fn.__name__, rejected, generated)
finally:
    case.doCleanups()
PY
```

A próxima validação requer uma cópia local autorizada com a origem
independente confirmada. Estes testes não demonstram uma omissão no
histórico real, nem permitem admitir exemplos no treino.
