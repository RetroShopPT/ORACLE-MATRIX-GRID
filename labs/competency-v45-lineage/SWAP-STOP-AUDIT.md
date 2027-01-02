# Diagnóstico de terminações SWAP

O indicador de resposta incompleta mistura várias situações. Para as
distinguir, usar `swap_stop_audit.observe` no ponto de chamada de
`decode_evidence`, com os mesmos seis argumentos, o próprio descodificador
em `evidence`, o EOS do tokenizador em `tokenizer_eos` e um Counter em
`counts`. Separar contadores por variante e por pergunta direta, baixa
ou alta. Preservar os sufixos intactos à entrada. Só publicar totais de
ensaios completos. Nunca guardar as respostas nem os IDs gerados.

A primeira dimensão indica EOS de geração, limite atingido sem EOS ou
saída mais curta sem EOS. A segunda identifica a presença do EOS do
tokenizador no conteúdo, outro controlo ou conteúdo sem controlos. A
primeira categoria tem precedência se ambos estiverem presentes. O
preenchimento depois do EOS de geração fica excluído. Atingir o limite
não prova que aumentá-lo resolva o problema. Um fim válido também não
prova que a resposta numérica esteja correta.

Executar `python -B -m unittest discover` e depois
`python -B bench_swap_stop_audit.py` com a dependência de transferência
no PYTHONPATH indicada em [SWAP-TERMINAL.md](SWAP-TERMINAL.md).
Nos 780 sufixos sintéticos de 1 a 4 tokens de um alfabeto de cinco símbolos,
o contrato original e a instrumentação deram as mesmas 328 rejeições
estruturais, 26 terminações válidas e 426 respostas incompletas.
Estas últimas distribuem-se por oito categorias. Não se pode recuperar
esta distribuição em avaliações antigas só com o número de incompletas.
Para retirar a instrumentação basta chamar diretamente o descodificador.
