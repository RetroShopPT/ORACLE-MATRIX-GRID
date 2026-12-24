# Qualificação de comparabilidade do benchmark de modelos — 2026-12-22

## Hipótese e referência

Uma comparação pelo mesmo conjunto de casos pode continuar inválida se o
motor, caminho, parâmetros de geração ou configuração de execução forem
diferentes. A referência foi o comparador do commit
`d6d3536f1122c10138ef61c5279560627e994a65`. As chaves antigas de
comparação não verificavam estes campos nem identidade fixada, e podiam
aceitar métricas de uma sessão incoerente.

## Ensaio isolado (sem inferência)

Usámos um par sintético válido e 12 alterações isoladas: revisão do motor,
configuração, digest inválido, percurso, seed, temperatura, limite de tokens,
contexto, escopo, ausência de identidade, incoerência de sessão e identidade
contraditória. O conjunto, os IDs, os resultados e as antigas chaves mantêm-se
iguais. O comparador de referência aceitou 12/12 pares inválidos; o candidato
rejeitou 12/12, aceitou o controlo válido e preservou ganhos/perdas por caso.
Para uma avaliação retomada em múltiplas sessões, mantém a comparação de
precisão, mas não calcula latência pareada, mesmo com métricas antigas
presentes nas linhas.

| Percurso | Referência: inválidos aceites | Candidato: inválidos aceites | Regressões |
|---|---:|---:|---:|
| Teste independente (Windows) | 12 | 0 | 26/26 unitários aprovados |
| Teste independente (Linux) | 12 | 0 | 26/26 unitários aprovados |
| Ambiente isolado suplementar | 12 | 0 | 26/26 unitários aprovados |

Os 15 grupos de assertivas do probe e oito do comparador histórico também
passaram nos três ambientes. Windows/Linux executaram com as guardas e locks
existentes, não por despacho GRID. O Mac não executou o ensaio. Os mesmos
casos em múltiplos ambientes não constituem novos exemplos de aprendizagem.

## Contrato de execução

O probe com checkpoint emite os metadados fixados pelo chamador e os
parâmetros/percurso usados pelo probe. O comparador exige ambos os contratos,
identidade SHA256 do modelo, configuração equivalente, mesmo escopo e
conjunto, e verifica as sessões. O campo `comparison_verified` significa
apenas que o contrato de metadados foi validado, não que os metadados
constituam uma atestação criptográfica do motor, backend ou hardware.
O chamador deve verificar previamente a revisão do modelo, o motor,
configuração efetiva (incluindo contexto no servidor llama.cpp), lease,
recursos e isolamento. Templates/tokenizadores nativos dos modelos podem
ser distintos; essa limitação deve ser registada no benchmark real.

A CLI normal falha perante relatórios antigos/incompletos. Para análise
histórica explícita existe `--legacy-unverified` e a função
`compare_legacy`: devolvem a comparação de acertos por caso, assinalam
comparação não qualificada e suprimem latência pareada. Não usar tais
relatórios para decidir routing ou promoção.

Reprodução na pasta `labs/model-eval`:

```sh
python -m unittest -q
python model_probe.py --selftest
python compare_reports.py --selftest
```

## Limites e próximo passo

A avaliação Qwen/Llama foi adiada antes do primeiro pedido por indisponibilidade
do lease do worker no momento de admissão. A disponibilidade observada numa
consulta anterior não é uma autorização para executar depois. O resultado
deste ensaio é exclusivamente melhoria da validade da comparação; não mede
precisão de Llama, aprendizagem dos pesos, TTFT ou latência do Morpheus.

Retomar a comparação congelada em janela elegível, com baseline e candidato
no mesmo nó, motor, configuração e percurso, identidade verificada e
prioridade interativa. Sem alteração em produção, treino, promoção, merge,
alteração de gates, versão ou publicação de dados privados.
