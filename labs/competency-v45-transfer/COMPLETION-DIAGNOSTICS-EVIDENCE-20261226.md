# V45: avaliação independente executada, diagnóstico de completude

## Resultado real, 26 de dezembro de 2026

A continuação única preparada pelo PR #47 adquiriu os leases existentes
e completou a comparação congelada, sem treino/promoção. O recibo de
recusa original permaneceu intacto. A avaliação foi feita no mesmo
Qwen2.5-Coder-1.5B-Instruct local, revisão
`83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 double quant fp16,
mesma instância PEFT com adaptador desativado/ativado, greedy, orçamento
16 novos tokens, lote 4, ordem alternada. O holdout congelado tem 68
casos sintéticos disjuntos, SHA-256
`d21c92a9859947d6ac27f1482a45aecba8bdc167b328ca71bbd3c9414644cbca`.
Digest do recibo final `ed8432af04f6f4b9a8120ebc2291abc5a9f96c0afc37582dd5ebc48e186c9c54`.
Pesos base: tamanho e metadados verificados e inalterados durante
avaliação; SHA integral dos pesos base **não** verificado.

| Medida no mesmo percurso | Base | Adaptador V45 |
|---|---:|---:|
| Tradução, exatidão estrita | 0/48 | 0/48 |
| Execução, exatidão estrita | 0/20 | 0/20 |
| Incompletas | 68/68 | 68/68 |
| Tempo total de lote P50 | 2587,661 ms | 2821,122 ms |
| Tempo total de lote P95 | 3214,127 ms | 3539,109 ms |
| Primeiro passo de descodificação P50 | 236,693 ms | 233,502 ms |
| Primeiro passo de descodificação P95 | 328,124 ms | 248,308 ms |
| Tokens de saída contabilizados | 436 | 435 |
| Tokens/s agregados | 12,000 | 10,858 |

17 lotes por braço; 68 pares completos enquanto **nenhuma resposta
cumpriu o contrato de completude**. 84,775 s de parede para a avaliação
pareada; carregamento 8,090 s. Pico CUDA alocado 1 741 978 624 bytes,
reservado 2 560 622 592 bytes. Não é TTFT do cliente, latência Morpheus
ou pico total do sistema. O candidato não supera a base: P50 total
+9,0%, P95 +10,1%, throughput -9,5%, sem ganho de exatidão.
**Rejeitar para promoção; não repetir o treino answer-only.**

O recibo conserva apenas flags agregadas, não os tokens/respostas.
Por isso não é possível determinar a causa de cada incompletude.
A soma das contagens até EOS (ou até o fim da sequência quando não
há EOS) permite uma conclusão limitada: pelo menos 44 em cada braço
tiveram contagem inferior a 16 (considerando mínimo 1 por resposta).
Nem todas as incompletudes podem ser explicadas somente por
esgotamento de 16 tokens sem EOS. Isso não prova qual token, se houve
EOS ou se a falha foi do modelo, configuração ou contrato.

## Hipótese: observabilidade estrutural sem alterar avaliação

A função opt-in `inspect_completion` reutiliza os retornos e as
rejeições do contrato existente, acrescentando apenas um enum:
terminal limpo/vazio/com controlo, orçamento com/sem controlo,
sequência curta sem EOS com/sem controlo. Nenhum caso incompleto
passa a correto. EOS+padding admitido e validação fatal preservados.
O contador separado exige braços/famílias fixos, totais e contagens
de incompletude coerentes com a avaliação pareada existente; não
substitui o teste de identidade por linha. Não guarda texto, tokens,
IDs, prompts ou respostas. Terminal vazio conta como estruturalmente
completo, não como correto.

Teste **independente** de CPU, Python 3.12.16: 26 métodos anteriores +
8 novos = 34/34. Dez sequências sintéticas fixas, não o holdout;
7/7 categorias verificadas, a referência anterior fornece zero
categorias estruturais, as flags e contagens permanecem iguais.
Cinco estruturas fatais continuam rejeitadas pelos dois percursos.
As regressões verificam scores idênticos, padding, EOS, controlo e
rejeição de contagens incompletas/inconsistentes.

11 rondas alternadas, 10 000 chamadas sintéticas por braço/ronda
(repetições, não exemplos novos):

| Medida | Contrato anterior | Diagnóstico |
|---|---:|---:|
| P50 / 10 000 chamadas | 35,437 ms | 64,825 ms |
| P95 / 10 000 chamadas | 57,222 ms | 107,134 ms |

P50 adicional ~2,94 microssegundos/chamada neste microbenchmark.
Inclui asserções de código/contagem; não é tempo de inferência.
Não há ganho de velocidade; há melhoria de capacidade de diagnóstico.
A função não foi instalada/ligada ao avaliador ativo nem usada
retroativamente para afirmar a causa da avaliação V45.

Reprodução na pasta `labs/competency-v45-transfer`:
```sh
python -B -m unittest test_frozen_transfer test_paired_run test_preflight test_token_contract test_completion_diagnostics
python -B bench_completion_diagnostics.py
```

Próximo passo: antes de outra avaliação de pesos, integrar o observer
num perfil experimental separado e testar o caminho com prompts
sintéticos de controlo novos, sem usar holdout como treino, mantendo
limites e validando distribuição de razões por competência. Não
repetir o candidato rejeitado nem enfraquecer o contrato para fabricar
ganhos. Sem mudança de política, checkpoint estável, cadência, lease
ou serviço. Rollback: não importar o observer; fonte anterior intacta.
