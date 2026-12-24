# MOVE.B D1,D0: competência conjunta OLIE/Morpheus/NEO68K (21-12-2026)

Hipótese única: decompor a instrução de registo direto do MC68000 numa
operação sobre byte, preservação do registo e cálculo do CCR. Comparar
o mesmo modelo fixo em pedidos diretos e instrução decomposicional.
O resultado de uma ferramenta não representa alteração de pesos.

## Referência independente

O [manual MC68000, §2.3](https://www.nxp.com/docs/en/reference-manual/MC68000UM.pdf)
especifica que os bits superiores de um registo de dados não são alterados
numa operação byte. O [manual de programação M68000, MOVE](https://www.nxp.com/docs/en/reference-manual/M68000PRM.pdf)
descreve N/Z segundo o resultado, X preservado e V/C limpos. Para MOVE.B
D1,D0, sendo b o byte baixo de D1:

- D0 novo = (D0 antigo & 0xFFFFFF00) | b.
- CCR novo = X anterior | (N se b >= 128) | (Z se b == 0).
- Não usar os 32 bits de D0 para N/Z; não limpar X. Não confundir MOVEA
  ou outros modos de endereçamento com este caso.
- No ARM64, BFI Wd,Ws,#0,#8 preserva os restantes 24 bits de Wd.
  Tratar os flags do 68000 explicitamente; o NZCV do ARM64 não contém X.

C por divisão/resto, Python por máscara, ARM64 por instrução nativa.
9/9 testes de unidade em Windows, Linux e Mac. Mesmos 24 704 vetores
sintéticos foram executados pelo C em todos os nós e pelo ARM64 no Mac
(Apple Silicon, corrente); saídas idênticas
SHA-256 `ee9b9541e03490c3b69062290e1433e8c8fc4ac89422dc90fb9f4b7ffa1d714f`.
Linux também compilou o ARM64 e confirmou a operação no objeto por
disassembly, sem executar esse objeto. Não inferir latência de produção
dos tempos desta execução de processos de teste. Réplicas não contam como
exemplos novos.

Em Linux, testemunha de emuladores independentes reutilizou os objetos
ON do ensaio DBcc da PR #13 de AmigaRecompKit (revisões documentadas
Musashi `313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd`, Moira
`990e3d574a12bfed5d8c8a7868ca9afb371a2824`).
O arquivo isolado não tem metadados Git, pelo que não se reivindica nova
verificação das revisões; hashes de objetos observados neste ciclo:
Moira `7091e2648d6c7c17ff2e5af2419f5456cf6f2012dfbc0a68266d5247697b2320`,
Musashi CPU `164a2c3263df697f8d7c89cc6a810ff0669a7dcd48fc1cf125165db829882f5c`,
ops `f19e4c0b66c3e0c810df950ad2bcf73156069f90d6e3ca40796e929173e117ba`.
8 192 casos (256 bytes × 32 CCR iniciais), D0/D1, SR e PC conferidos:
Musashi 8192/8192, Moira 8192/8192. Não é teste de ciclos, faults,
endereçamento de memória, runtime Faithful ou XTREME.

## Avaliação independente do modelo (Windows, GPU)

Qwen2.5-Coder-1.5B-Instruct NF4, revisão
`83c0546c452cd88e9908dcfa0968418d5e3da467`, mesmo adaptador experimental
fixo `continuous-000184`, sem treino. 16 casos congelados antes da
inferência; excluídas 3 536 chaves projetadas de treino/validação/teste
da linhagem, banco M68K v44 completo, bancos v42, prática M68K/ARM64 e
pools anteriores. 0 sobreposições reconhecidas; C confirmou 16/16.
59 500 linhas v42 não reconhecidas pela projeção genérica, nenhuma com
o padrão textual alvo pesquisado; não comprova ausência de paráfrases
ou conhecimento da pré-formação. V44 não gera o domínio ARM64; v42 e
prática ARM64 foram auditados. A primeira preparação falhou por tentar
esse domínio não suportado; corrigida antes de congelar ou inferir.

Holdout SHA-256 `31c23359a7b79e8f65c82292a1a53515c6e0da3072e326259f2c81e5a16517e7`;
4 casos de regressão anteriores SHA-256
`a7024acea227269f60cb98a0fd49c4b659aa6af7dabe211d0d66c9c19177379b`.
Não publicar operandos ou respostas, nem admitir ao treino.

Mesmo formato (D0 hex 8 dígitos, CCR hex 2), 24 tokens, greedy, batches 4,
ordem alternada por batch, mesmo modelo. Sem ferramentas na geração.
A variante fornece apenas as regras/subpassos, não os resultados.
Admissão existente à primeira tentativa, 0 s de espera.

| Indicador | Direta | Decomposta |
|---|---:|---:|
| D0 e CCR corretos em conjunto | 0/16 | 0/16 |
| D0 correto | 0/16 | 0/16 |
| CCR correto | 0/16 | 0/16 |
| Respostas não parseáveis | 0/16 | 16/16 |
| Bits D0 superiores preservados (respostas parseáveis) | 15/16 | n/a |
| Byte baixo correto (respostas parseáveis) | 1/16 | n/a |
| X correto (respostas parseáveis) | 16/16 | n/a |
| N/Z/V/C corretos individualmente | 7/7/5/12 de 16 | n/a |
| Geração total dos 16 pedidos | 20,202 s | 20,921 s |
| Mediana batch | 4,968 s | 5,226 s |

Regressão independente das famílias ADD.B/SUB.B: 1/4 -> 1/4, como
anteriormente, prompt anterior mantido. Load 8,125 s, pico alocado
1 752 785 408 bytes. Não armazenámos respostas textuais, pelo que a
variante não parseável não pode ser diagnosticada numericamente:
não declarar 16 erros numéricos; são 16 falhas de contrato.
A sugestão decomposicional falhou em melhorar precisão e formato.
Rejeitar esta abordagem/prompt de 24 tokens, não repetir answer-only
nem aumentar versão. Referências determinísticas independentes corretas,
sem ganho nos pesos. Próxima hipótese: separar o cálculo do byte/flags e
o contrato de resposta em subtarefas verificáveis com resposta curta;
avaliar noutro holdout, comparar com a referência do modelo, sem treino
até obter evidência independente. A integração determinística do
Morpheus permanece experimental, não alterada por este ciclo.

## Reprodução

`python -m unittest -v test_move_byte`, `python check_reference.py --cc cc`;
no ARM64 nativo `python check_reference.py --cc clang --arm`.
O testemunho dos emuladores requer os headers e objetos compatíveis
descritos acima. A variante pública model_eval.py exige as fontes
locais existentes e seeds privadas como argumentos (não incluídas);
o modo verify-existing reproduziu o manifesto congelado byte por byte
em termos de valores JSON sem voltar a inferir. Não executar novamente
a avaliação concluída. Testes diretos por nó, não jobs distribuídos
pelo GRID. Nenhuma alteração ao modelo, gates, serviços, versão ou
runtime Faithful/XTREME.
