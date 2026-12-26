# Diagnóstico pareado de completude: qualificação em CPU e discrepância EOS

Hipótese única: ligar a observação do PR #48 ao percurso de scoring
pareado existente sem alterar resultados, e localizar uma causa possível
de incompletude. O candidato V45 anteriormente rejeitado não foi repetido.

## Contrato e controlos

`run_token_pairs` recebe sequências de tokens ordenadas por prompt e
delega a avaliação a `run_pairs`, derivando a contagem de tokens do
contrato existente. Diagnóstico desligado e ligado usam o mesmo
`decode_evidence`/scoring estrito. Só no modo ligado acrescenta contagens
por braço/família, verificadas contra os scores. Não se devolvem textos,
tokens, prompts ou IDs de linhas. A interface posicional não prova que
um gerador externo não troca dois resultados válidos; mantém-se essa
limitação do avaliador anterior.

14 controlos originais de estrutura de tokens, 28 sequências por par,
sete categorias em cada família/braço. Um controlo adicional reproduz
cinco respostas incompletas por braço com pontuações e contagens de
tokens iguais, mas causas diferentes: payload de controlo antes do
terminal vs sequência curta sem terminal. Uma incompatibilidade EOS
artificial reproduz também a rejeição de texto com resposta visível
correta. Não readmitir respostas incompletas. Casos inválidos, interrupção,
batch parcial, identidade duplicada, timing inválido, padding, alternância
e cauda de lote continuam cobertos.

45/45 métodos de teste em CPU independente x86-64 e WINDOWS-01:
34 anteriores (incluindo os do PR #48), 11 novos. Windows executou
em diretório isolado com os leases existentes; CPU observada 0,9–4,8%,
RAM disponível ~19,2 GiB; não carregou modelo nem utilizou GPU. Os
11 blobs pai foram comparados com o commit PR #48 antes dos testes.

## Comparação mesmo percurso sintético

9 rondas alternadas/rotativas, 150 comparações pareadas por variante e
ronda (repetições, não novos exemplos). As flags, scores, contagens de
tokens e campos de timing sintético são idênticos nos três percursos.
Tempos de parede em ms por ronda de CPU, incluindo scoring e verificação
da igualdade, não inferência nem TTFT Morpheus.

| Ambiente | Referência P50/P95 | Adaptador desligado P50/P95 | Adaptador ligado P50/P95 |
|---|---:|---:|---:|
| x86-64 independente | 33,081 / 60,761 | 39,075 / 43,405 | 49,912 / 53,086 |
| WINDOWS-01 | 78,157 / 87,008 | 83,225 / 94,521 | 117,811 / 129,618 |

Windows: +39,654 ms por ronda, ~0,264 ms por comparação inteira
(28 sequências). O observador acrescenta custo, não aceleração.
A vantagem é observabilidade: 0 → 7 categorias. Sem ganho de pesos.

## Discrepância concreta nos metadados do modelo público

Os quatro ficheiros de metadados (configuração base, configuração de
geração, tokenizer e configuração do tokenizer) da revisão previamente
avaliada de Qwen2.5-Coder-1.5B-Instruct, conferidos contra os hashes do
recibo anterior, foram lidos sem carregar pesos. A configuração base e
a configuração de geração declaram EOS 151643 (o mesmo ID que o pad do
tokenizer); o tokenizer declara EOS 151645, cujo token declarado aparece no template de
chat. Este ID é especial e não pertence ao conjunto
EOS da configuração de geração. O caminho da avaliação anterior
passava o EOS de `generation_config` ao gerador e ao contrato estrito.
Se a emissão contiver o terminal de chat como payload antes do EOS
configurado, o contrato rejeita-a; a discrepância é uma causa plausível
e verificável nos metadados, não uma atribuição retroativa de todas as
136 respostas incompletas. Os tokens da avaliação anterior não foram
persistidos. O valor efetivo na instância runtime ainda não foi medido.

Preparou-se um controlo novo, apenas com o modelo base e cópia de
literais decimais (não M68K/ARM64, nem holdout V45), para contrastar em
staging a política de EOS original com a união explícita do terminal
de chat, com os mesmos prompts, orçamento 16, quantização e percurso,
sem mudar a configuração em disco ou o contrato de scoring. A tentativa
foi adiada antes de carregar o modelo ou adquirir lease, pela margem
GPU insuficiente (4249 MiB livres, utilização 29%; gates 6000 MiB/10%).
0 pares, nenhum ganho de modelo inferido. Não repetir o candidato V45.
A próxima avaliação deve confirmar a discrepância efetiva, a ocorrência
de terminal de chat e o efeito causal no controlo novo; só depois
propor como corrigir o protocolo de futuras avaliações. Nenhuma
mudança automática dos gates ou da estratégia de produção.

## Reprodução (sem modelo)

Na pasta `labs/competency-v45-transfer`:
```sh
python -B -m unittest discover
python -B bench_diagnostic_pairs.py
```

Não copiar para produção; apenas fontes novas, guardar o pai do PR #48.
O rollback consiste em não importar o adaptador. As filas, o modelo e
os recibos originais permanecem intactos.
