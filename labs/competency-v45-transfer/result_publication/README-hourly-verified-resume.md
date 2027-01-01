# NEBU · Retoma de um lote com horas posteriores pendentes

Numa recuperação horária por lotes, o plano pode abranger apenas o início da fila. Antes de escrever e antes de avançar o cursor, é preciso verificar a ausência de ficheiros nas horas pendentes fora do plano. Em 256 cenários sintéticos com 89 horas, esta verificação eliminou 21 aceitações indevidas sem rejeitar prefixos válidos.

A experiência combina a leitura do prefixo, a retoma de um plano imutável
e uma nova leitura dos resultados no mesmo diretório local. O chamador
mantém as duas exclusões existentes e fornece os dois hashes independentes,
a janela UTC completa e uma função de verificação de recursos e pausas.
O módulo não agenda tarefas nem concede permissões.

A referência inspeciona apenas o âmbito do plano. Para a comparação,
exige-se que a janela completa seja consistente. Por exemplo, com quatro
horas no plano, um ficheiro da quinta hora impede qualquer escrita
mesmo quando os quatro primeiros ficheiros ainda estão ausentes.
O verificador anterior não tinha a responsabilidade de verificar a quinta hora.

A partir desta pasta, executar `python -B bench_hourly_verified_resume.py`
e `python -B -m unittest -q test_hourly_verified_resume test_hourly_prefix_readback test_hourly_batch_replay test_hourly_pending_prefix`.
Os dois métodos recebem árvores equivalentes. Variam as presenças de dois
antecedentes, quatro horas planeadas e a primeira e última horas do resto da fila.

| Classificação da janela | Inspeção do plano | Retoma verificada |
| --- | ---: | ---: |
| Corretas | 235/256 | 256/256 |
| Aceitações indevidas | 21 | 0 |
| Rejeições indevidas | 0 | 0 |
| Novos ficheiros em árvores inicialmente inválidas | 0 | 0 |

Os 39 testes cobrem também interrupção a meio da escrita, retoma com o
mesmo plano, repetição sem alteração dos ficheiros e conflito tardio.
Um conflito depois da escrita exige nova verificação com os mesmos hashes.
Não há transação global, garantia contra falhas de alimentação ou proteção
contra escritores que ignorem as exclusões. Preservar os ficheiros já escritos.
A comparação mede classificação e integridade, sem inferência ou treino.
