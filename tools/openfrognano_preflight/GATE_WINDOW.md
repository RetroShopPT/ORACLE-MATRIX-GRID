# Janela limitada de staging — 25/12/2026

Hipótese: uma única leitura do gate pode perder a janela entre ciclos do worker; uma espera limitada, sem adquirir leases ou manter locks durante a espera, permite retomar a transferência sem alterar o coordenador.

## Comparação
- Percurso sintético idêntico: leitura única 0/1 oportunidades; janela limitada 1/1, após duas leituras negativas. Não é benchmark de inferência.
- 16/16 grupos de testes aprovados em ambiente Python independente e no Windows (0,216 s no Windows).
- Configuração do ensaio: máximo 90 s, intervalo 8 s, paragem por pausa ou proprietário de staging. Mantêm-se os gates de recursos e exclusão mútua existentes.
- Nos quatro ensaios sequenciais, a disponibilidade instantânea de GPU não significava disponibilidade do lock do worker.
- O primeiro ZIP retomou 143 654 912 bytes já presentes; o segundo retomou 265 289 728 bytes. Ambos foram publicados como artefactos completos após verificação de tamanho e SHA-256. Total: 780 986 837 bytes; estes valores representam payload reaproveitado, não tráfego de rede medido.

| Artefacto | Bytes | SHA-256 verificado |
|---|---:|---|
| llama-b13368-bin-win-cuda-12.4-x64.zip | 389543210 | 3295675782a69300436556f588fc56c3bd09200c6c9a259aca1114c0bcd56654 |
| cudart-llama-bin-win-cuda-12.4-x64.zip | 391443627 | 8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6 |

## Limites e próximo passo
O quarto ensaio terminou com RuntimeError, coincidindo com gate novamente indisponível (worker). O diretório final de runtime não foi publicado. A extração é transacional e os dois ZIPs verificados ficaram preservados. Não se alterou a cadência, a política de locks, o runtime de produção, modelos ou versões; não houve execução do binário, download dos pesos ou avaliação do modelo. Retomar exclusivamente a extração isolada quando o gate existente permitir, sem descarregar de novo os ficheiros. Após staging, qualificar CLI/CUDA com a aquisição de lease aplicável e só então prosseguir para o modelo Q4. Nenhum ganho de precisão ou latência de Morpheus foi demonstrado.
