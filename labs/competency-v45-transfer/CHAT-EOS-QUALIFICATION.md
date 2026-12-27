# Qualificação experimental do terminal de chat

Base: PR #55, commit `b382425861995085781eb15c859623d298fd6005`.
O diagnóstico anterior encontrou uma diferença entre o EOS declarado pelo
tokenizer e a configuração de geração de um modelo base. Essa diferença não
prova a emissão efetiva do token, nem explica retroativamente respostas
incompletas. O código de avaliação real continua separado e não é alterado.

A [documentação Transformers sobre templates](https://huggingface.co/docs/transformers/main/en/chat_template_basics)
descreve o prompt de geração e o fecho explícito de mensagens.
A [documentação de geração](https://huggingface.co/docs/transformers/en/llm_tutorial)
distingue o conjunto de IDs que termina a geração. O candidato só qualifica
uma união experimental se a declaração corresponder ao token especial
individual e se o fecho for observado, tanto no texto renderizado como na
tokenização do fim da mensagem assistant, em três controlos públicos.
Confirma identidade do conteúdo, posição e unicidade do terminal, prefixo e
sufixo apenas de whitespace; rejeita controles no payload/sufixo, tokenização
inconsistente e novo EOS que seja pad. Templates mais complexos podem ser
legítimos e não suportados: abstém em vez de alterar a política.

## Evidência independente (CPU)

Dez fixtures originais, uma positiva e nove negativas, escolhidas para
expor o limite da condição puramente baseada nos metadados. O baseline
reproduz essa condição específica, não executa um modelo. Ambas as
variantes recebem os mesmos casos; as etiquetas são conhecidas por
construção. Baseline 1/10 corretos (9 falsos aceites), candidato 10/10
(0 falsos aceites, 0 falsos rejeitados). 120 rondas alternadas de medição
do conjunto completo: P50 0,001457 -> 0,987486 ms; P95 0,004337 ->
2,824489 ms. O custo é adicional; não representa aceleração.
63/63 métodos de teste em Linux x86_64 independente, incluindo 55
do parent e 8 novos. Os 15 módulos Python do parent foram comparados
com os blobs no commit indicado.

O controlo de inferência base-only e o ensaio do tokenizer real no nó
autorizado foram adiados antes de qualquer carregamento por recursos
e aquisição de lease respetivamente. Portanto a qualificação real
continua pendente. Não repetir o candidato V45 nem o seu holdout.
Nenhum modelo, configuração, treino, dataset, gate ou serviço alterado.

## Reproduzir

```sh
python -B -m unittest discover -q
python -B bench_chat_eos_qualification.py
```

O módulo usa callbacks de tokenizer local confiáveis, não executa código
remoto, não gera texto, não persiste conteúdos nem sequências, e só
propõe IDs para ensaio separado. Não é uma garantia contra um tokenizer
hostil nem prova semântica de todos os templates. O rollout, se justificado
por inferência real, requer avaliação independente e autorização aplicável.
