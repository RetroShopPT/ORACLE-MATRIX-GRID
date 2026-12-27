# Qualificação real do terminador de chat (experimental)

## Problema e hipótese

No diagnóstico de completude do V45, a configuração de geração antiga declara
apenas o EOS 151643, enquanto o tokenizer declara 151645. A divergência isolada
não justifica alterar a política de geração. A hipótese do PR #59 é que a template
real encerra uma mensagem de assistente com 151645, depois de preservar o
prefixo e conteúdo. O PR #61 distingue transições emparelhadas de resultados
marginais; o PR #62 preserva a categoria de recusa de lease.

## Resultado medido, sem inferência

Ensaio local Windows, Python 3.12.16, Transformers 4.57.6, tokenizer
Qwen2.5-Coder-1.5B-Instruct já existente. Os quatro ficheiros de metadata foram
verificados contra os hashes previamente registados. Ambos os leases foram
adquiridos pelo mecanismo existente e os guardas de prioridade e recursos
aprovados. Sem carregar pesos, usar GPU, realizar treino ou alterar configuração.

| Controlo | Resultado |
| --- | --- |
| EOS legado | 151643 |
| PAD | 151643 |
| EOS declarado pelo tokenizer | 151645 |
| Controlo real de renderização/tokenização/descodificação | 3/3 |
| Qualificação | explicit_terminal_observed |
| Conjunto **proposto só para experiência** | [151643, 151645] |
| Testes unitários da qualificação, Windows | 8/8 |
| Carregamento do tokenizer | 451,790 ms (uma medição) |
| Qualificação dos três controlos | 45,495 ms (uma medição) |

A comparação sintética do PR #59 foi executada no mesmo ambiente e percurso:
10 fixtures, 120 rondas; regra de metadata isolada 1/10 e 9 falsos positivos;
qualificação de fronteira 10/10 e zero falsos positivos/negativos. P50/P95
por conjunto de 10 fixtures: 0,0038/0,0059 ms contra 2,42245/3,7405 ms.
É um custo de qualificação, não a latência de resposta do Morpheus.

Código e testes já disponíveis nesta cadeia experimental:
`chat_eos_qualification.py`, `test_chat_eos_qualification.py`,
`bench_chat_eos_qualification.py`. A execução nativa foi pelo mesmo
qualificador e teste unitário (sem modificar os três ficheiros).
Os hashes SHA-256 usados na execução são fornecidos no JSON adjunto.

## Limites e próximo passo

A experiência comprova a semântica de três controlos fixos; não determina
como o modelo realmente gera tokens, se termina correctamente, nem se
a precisão melhora. Nenhuma avaliação de pesos, holdout, treino ou promoção.
A remediação continua pendente. Próximo ensaio: controlo base-only emparelhado
com o EOS legado contra o conjunto proposto, mesmo modelo, prompt, parâmetros e
percurso; verificar prefixos, razões de fim, completude, latência e resultados
independentes. Sem repetir o candidato rejeitado ou alterar EOS de produção.
Só avançar sob os leases e margens existentes.

O resultado JSON é uma transcrição sanitizada dos valores medidos, não um
recibo bruto nem um novo benchmark de modelos. Não inclui caminhos privados,
dados de treino, conversas, credenciais, configurações ou logs privados.
