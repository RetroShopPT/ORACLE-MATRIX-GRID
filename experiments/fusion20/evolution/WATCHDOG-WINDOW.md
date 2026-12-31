# Revisão de observações consecutivas

Um par de leituras consecutivas pode ocorrer em menos de quatro minutos. Se ambas assinalarem quarentena e recovery_required, o diagnóstico deve sinalizar revisão imediata mesmo com o router pronto. Separar essa condição de duas falhas do router. No ensaio de 18 segundos, o diagnóstico por janela recuperou 16 de 16 pares críticos sem falsos positivos em 240 controlos. A duração entre leituras não mede a duração da avaria.

## Método

A função review analisa uma sequência ordenada do mesmo nó e da mesma origem. Utiliza os validadores de dados da experiência quarantine_signal. A referência assess exigia um intervalo entre 240 e 360 segundos. Aos 18 segundos, devolvia unknown em todos os 256 casos. Aos 300 segundos, ambos os métodos sinalizaram os 16 pares críticos sem falsos positivos. Cada conjunto cruza quatro estados de reserva e dois estados por serviço nas duas leituras. Resultados sintéticos, sem estimativa de sensibilidade em produção.

A janela conserva os pares anteriores mesmo quando as últimas duas leituras já parecem normais. Um intervalo curto recebe a indicação short. Os IDs identificam observações, sem pressupor dois períodos agendados nem causas independentes. A fonte deve garantir um registo por leitura. Um salto de ID, intervalo superior a 360 segundos ou dados de reserva inválidos interrompem a sequência e exigem nova verificação. Um par válido posterior pode continuar a justificar revisão imediata. Um resultado vazio em latest_signals não comprova disponibilidade. O campo recheck só indica necessidade de verificar os dados da janela, sem avaliar o estado dos motores ou as tarefas.

O chamador deve validar a situação atual nos serviços e nos registos de trabalho. Uma recuperação requer evidência separada do percurso normal e do progresso após a retoma. A função não envia notificações, não atua sobre reservas nem altera o vigilante. Para evitar alertas duplicados, reconciliar com o incidente existente antes de comunicar. A reversão consiste em retirar os quatro ficheiros da experiência.

```sh
python3 -B -m unittest test_quarantine_signal test_watchdog_window
python3 -B bench_watchdog_window.py
```
