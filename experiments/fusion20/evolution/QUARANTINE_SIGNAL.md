# MORPHEUS · Revisão de quarentena com o router disponível

O router pode responder a pedidos de inventário durante uma quarentena.
O objetivo é detetar dois avisos consecutivos de recuperação pendente
mesmo que a disponibilidade HTTP não tenha mudado. O sinal pede revisão.
Não estabelece a identidade do proprietário, não prova continuidade entre
amostras e nunca autoriza libertar uma reserva.

Passar a `assess` duas projeções cronológicas obtidas localmente com o
identificador e a data UTC da linha do vigilante e os campos de quarentena
do respetivo detalhe. Usar datas em formato Python `isoformat()` UTC
e a hora atual do mesmo relógio em `now`. O ensaio admite intervalos de
240 a 360 segundos e idade final até 360 segundos. Leituras inválidas,
antigas ou em falta dão `unknown`. `check_next` assinala uma primeira
ocorrência e `review_required` a repetição. `no_repeat` não garante
disponibilidade. Verificar separadamente serviço, progresso e retoma.
A função não agenda tarefas, envia alertas ou altera estado.

## Ensaio sintético

Executar `python -B bench_quarantine_signal.py` e
`python -B -m unittest test_quarantine_signal` nesta pasta.
Cruzaram-se quatro estados de reserva e duas disponibilidades por serviço
em duas amostras. O alvo é exclusivamente o par de avisos de recuperação.
Usar duas indisponibilidades do router como aproximação detetou 4 dos 16
pares alvo e assinalou 60 dos outros 240. A leitura da reserva detetou
16/16 sem sinalizar nenhum dos 240 restantes. Uma falha do router continua
a exigir diagnóstico próprio. A aproximação é um controlo experimental,
sem pretensão de representar a política instalada.

Em Python 3.12.16 passaram os 65 testes selecionados de lease, histórico
e diagnóstico do router na referência e os mesmos testes mais seis na
candidata. Todos os exemplos são sintéticos e reservados para avaliação.
