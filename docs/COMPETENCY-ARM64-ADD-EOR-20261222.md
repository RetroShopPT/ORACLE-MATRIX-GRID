# ARM64 v47 — ADD/EOR, diagnóstico de subpasso (22-12-2026)

Hipótese única: numa sequência A64 `add w0,w0,w1; eor w0,w0,w1`, separar a adição modular prevista pelo modelo e compor o EOR com uma ferramenta exata melhora a resposta? Esta família existe no gerador v47: 123 etiquetas reconhecidas coincidiram com a decomposição Python na geração observada. Não é uma avaliação desses exemplos de treino.

Referência: documentação Arm [ADD shifted register](https://support.arm.com/documentation/ddi0602/2024-03/Base-Instructions/ADD--shifted-register---Add--shifted-register--) e [EOR shifted register](https://support.arm.com/documentation/ddi0602/2021-12/Base-Instructions/EOR--shifted-register---Bitwise-Exclusive-OR--shifted-register--). O caso limitado é W0/W1, sem shift e sem avaliação de flags. Primeiro soma módulo 2^32, depois XOR com W1 original. Exemplo sintético: W0=1, W1=1 -> 2 -> 3; executar em ordem inversa dá 1. Fronteira: 0xffffffff+1 -> 0; XOR 1 -> 1. Não extrapolar para outros registos, flags ou blocos completos.

## Verificação independente
- 4265 casos sintéticos únicos, mesmos em Windows/Linux/Mac: 4265/4265 por nó (C vs Python). No Mac ARM64 nativo, as instruções ADD/EOR executadas também coincidiram com C. Réplicas nos três nós não são novos casos.
- 9/9 testes unitários em cada nó. Regressão Windows das rotas MOVE.B e evidência emparelhada: 6/6 + 10/10. Nenhum runtime Faithful ou XTREME alterado. Testes diretos isolados; não alegar despacho GRID.
- 12 pares frescos de avaliação (seis carry e seis sem carry), exclusivamente avaliação, referência C independente 12/12. SHA-256 `ea069093e3aed12fb5af2a00cd8e701dd40a1634e2659d69f701932819ac28c7`. Revisão do relatório recente v47 confirmada por regeneração do batch e hashes das divisões. Excluídas 85905 projeções de pares de operandos das gerações v47 observadas (29 300 linhas ARM64 + 29 300 M68K), bancos locais v41/v42/dataset-v1, práticas, quatro manifestos experimentais anteriores e conjunto sintético diferencial. Zero sobreposição nessa projeção; linhas não reconhecidas, outros bancos e pré-treino não certificados. Nenhum exemplo admitido a treino.

## Resultado do modelo
Qwen2.5-Coder-1.5B-Instruct, revisão `83c0546c452cd88e9908dcfa0968418d5e3da467`, NF4 dupla quantização, FP16, sem adaptador, geração determinística máx. 24 tokens em ambos os percursos, batch 4, ordem alternada. Lease existente adquirido após 72,313 s de espera. A mesma instrução de saída decimal foi usada para ambos os percursos.

| Medida | Direto (modelo) | ADD modelo + EOR ferramenta |
|---|---:|---:|
| Respostas finais exatas | 0/12 | 0/12 |
| Erro de formato do modelo | 2/12 | 0/12 |
| ADD intermédio exato | não aplicável | 0/12 |
| Tempo total de geração (3 batches) | 11,251 s | 6,735 s |
| Mediana de geração por batch | 4,203 s | 2,235 s |

Pico alocado CUDA 1 214 555 136 bytes; carregamento 8,094 s. A ferramenta integral validada em C acertou 12/12, separadamente do modelo. XOR é bijetivo em W0 para W1 fixo, portanto não corrige um ADD errado. O formato melhorou, mas não houve precisão superior: rejeitar a decomposição assistida por modelo neste escopo. Não é comparação de pesos/adaptadores nem melhoria do Morpheus em produção. Os tempos são geração local por batch, não TTFT, HTTP ou iPhone.

## Reprodução do verificador (casos sintéticos, não holdout)
```sh
cd labs/competency-arm64-block
python -m unittest -v test_block
python differential.py --cc cc
```

Não publicar entradas/saídas individuais do holdout nem repetir o ensaio rejeitado. Próximo: se a rota atual não cobrir este bloco, testar uma extensão estritamente tipada e opt-in no Handler isolado, com guardas e comparação nativa no mesmo percurso, ou retomar hipótese Faithful independente conforme evidências. Manter a remediação de aprendizagem pendente; nenhum treino, promoção, merge ou alteração de produção.
