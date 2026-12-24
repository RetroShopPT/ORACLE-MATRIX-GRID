# Morpheus — rota determinística em staging: byte baixo (21-12-2026)

Hipótese única: integrar a competência de byte baixo unsigned uint32 no
handler HTTP existente, sem modificar a produção nem confundir ferramenta
com aprendizagem do modelo. Continuação de 69cc042.

## Contrato

- Opt-in, Windows, modelo AUTO, uma mensagem de utilizador, texto canónico
  em inglês, literal decimal sem zeros à esquerda ou hexadecimal de oito
  dígitos maiúsculos, valor uint32.
- Orçamento explícito 16–512 tokens; streaming booleano opcional; não aceita
  opções adicionais, contexto, instruções de sistema ou formatos alternativos.
- Fallback original recebe os mesmos argumentos, sem alteração; política
  de admissão/pausa injetada pelo chamador. Não altera o gateway quando
  importado, nem instala ou ativa automaticamente a rota.
- Resultado decimal da máscara 255; referência C independente da etapa
  anterior usa resto 256. Não representa efeitos de instruções M68K.

## Validação medida

Windows e Linux: 4/4 grupos de testes em cada nó; 2 055 palavras sintéticas,
ambas as representações, 4 110 chamadas elegíveis por execução. Mesmos
vetores em ambos os nós (não somar como exemplos novos). Controlos de
ambiguidade, opções, mensagens, pausa, nó, orçamento e fallback.
Linux executou diretamente, não através do scheduler.

Handler Morpheus real importado num processo isolado, porta loopback
efémera, conjunto congelado anterior de 24 palavras e duas representações,
mantido exclusivamente para avaliação (96 chamadas de transporte, 24
palavras únicas). Sem reutilizar perguntas em treino. Não publicar os
operandos congelados, respostas, configurações ou dados locais.

| Percurso experimental | Exatas | P50 total | P95 total | TTFT P50 | TTFT P95 |
|---|---:|---:|---:|---:|---:|
| HTTP JSON local | 48/48 | 1,449 ms | 1,678 ms | n/a | n/a |
| HTTP SSE local | 48/48 | 1,521 ms | 2,078 ms | 1,372 ms | 1,890 ms |

Todas as respostas terminaram com stop; SSE com terminador válido.
Controlos do handler: saudação e cálculo existente iguais antes/depois,
proxy não autorizado rejeitado: 3/3. Teste reproduzível adicional com
fallback sentinela (sem inferência): 20/20 pedidos elegíveis, 5/5 controlos;
mediana HTTP 1,497 ms, primeira parte SSE 1,361 ms. Não é uma referência
de latência do modelo.

A comparação nativa pré-registada pretendia três palavras do mesmo conjunto
(6 pedidos, dois formatos, 16 tokens, JSON); duas tentativas ficaram
adiadas antes de executar qualquer inferência pelo gate de recursos/lock
existente (segunda espera limitada a 30 s). Zero pares de referência
concluídos. Não se pode afirmar aceleração ou ganho de precisão face ao
Morpheus de produção, nem comparar as latências desta rota HTTP com a
geração batch de NF4 anterior. Nenhum peso treinado, modelo promovido,
gate alterado, serviço reiniciado ou rota de produção ativada.

## Reproduzir

```sh
cd labs/competency-exact-route
python -m unittest -v test_exact_low_byte_route
python test_gateway_contract.py /path/to/research-v4
```

O segundo teste requer o gateway autorizado existente e corre apenas em
loopback com sentinela, proíbe chamadas externas. Não contém o holdout
congelado. A referência nativa não deve ser forçada; retomar apenas os
pares ainda pendentes durante uma janela segura com admissão existente.
Depois: completar a comparação emparelhada e regressões do percurso
Morpheus, antes de considerar qualquer implantação. Sem novo daemon,
coordenador, merge ou alteração de versão.
