# Retoma de publicação do histórico horário (experimental)

## Hipótese

A publicação exclusiva de cada JSON do PR #46 evita ficheiros finais
truncados, mas não garante retoma de um conjunto de três ficheiros.
O percurso de referência do relatório horário verifica previamente a
ausência de todos os destinos e publica feedback, auditoria e comparação
por ordem. Um processo interrompido depois do primeiro ou segundo
ficheiro deixa um prefixo válido que impede repetir o percurso; mesmo
depois do terceiro, a repetição falha por colisão.

O candidato reutiliza **sem alterações** `publish_json_once` do PR #46.
Antes de criar qualquer resultado, guarda um plano canónico imutável
para a hora, com os três objetos e a cadeia SHA-256
feedback → auditoria → comparação. Na retoma, lê esse plano, não volta
a calcular o relatório a partir de dados, filas ou relógios que mudaram.
Verifica todos os destinos antes de escrever e só adota conteúdo com
bytes *exatamente iguais* ao plano persistido. Um ficheiro legado sem
plano, conflito, hash inválido ou nome não regular falha fechado.
Nenhum ficheiro final é substituído ou eliminado.

## Referência e medição (26/12/2026)

A referência reproduz a pré-verificação de ausência e as três publicações
exclusivas do percurso de auditoria, usando os hashes previamente
calculados para obter os mesmos bytes. Ambos os braços executam o mesmo
conjunto sintético, no mesmo Python 3.12.16, Linux x86-64 independente
(não um nó GRID), diretórios temporários novos, subprocessos e sem rede,
GPU, modelos ou treino. Payloads de 8 227, 16 611 e 33 037 bytes. O plano
adicional ocupa 58 075 bytes. Alternância da ordem dos braços para reduzir
viés temporal. O processo termina com `os._exit(73)` após a primeira,
segunda ou terceira publicação: 8 repetições por fronteira e por braço.

| Métrica | Referência | Candidato |
|---|---:|---:|
| Retoma reconhecida, cadeia completa e bytes corretos | 0/24 | 24/24 |
| Prefixo existente preservado (SHA-256 e mtime) | 24/24 | 24/24 |
| Publicações sem interrupção byte-idênticas | 24/24 | 24/24 |
| P50 processo completo sem interrupção (ms) | 126,061 | 175,782 |
| P95 processo completo sem interrupção (ms) | 264,449 | 279,176 |
| P50 tentativa de retoma (ms) | 114,579 | 106,528 |
| P95 tentativa de retoma (ms) | 168,198 | 221,266 |

Os 24 casos incluem 8 interrupções depois de todos os três resultados
existirem; nos restantes 16 há uma publicação incompleta. A referência
preserva os ficheiros mas não consegue confirmar a retoma. A latência
inclui arranque do subprocesso, fsync e leitura/verificação; o baseline
de retoma falha, pelo que não é um speedup comparável. Há custo adicional
na primeira publicação. A melhoria demonstrada é **fiabilidade do
percurso isolado**, não latência do Morpheus nem qualidade de pesos.

O controlo adicional de interrupção após o plano e antes do feedback
também retoma. 25/25 testes aprovados (16 novos e 9 regressões exatas
do PR #46). Incluem morte entre publicações e dentro da criação do hard
link, antes do link do plano, plano errado, colisões, concorrência de
planos iguais e diferentes, ficheiro truncado, JSON semanticamente igual
mas byte-distinto, limites, ligação simbólica e cadeia inválida.
O alias temporário residual de outro processo fica intacto.

Reprodução no diretório deste módulo:

```bash
python -m unittest -v test_hourly_bundle test_publication
python bench_bundle.py
```

O recibo sintético está em `bench-bundle-result.json`. Base exata de
`publish_once.py`: Git blob `8687ee05f6aee0865dc0397ae8e9ddfbbc66bb9f`;
`test_publication.py`: `33afe8b29f641a032945c8a226f9957b4dff9646`.
Não se alteraram estes dois ficheiros.

## Integração futura e limites

- O chamador continua responsável pelo lease existente, validação da
  hora fechada e integridade da hora anterior, identidade da fonte e
  privacidade. Nomes de feedback/auditoria exclusivos por hora.
- Em staging, preparar os três objetos **antes** da primeira publicação.
  Calcular links com `digest(obj)`; validar o plano e chamar
  `publish_bundle(root, plan)`. O diretório local confiável
  `hourly-publication-plans` e `hourly-comparison` têm de existir.
  Em retomada, usar `resume_bundle(root, hour)` sem recolher novas
  métricas. Se não existir plano nem ficheiros finais, pode construir um
  novo plano; se já houver ficheiros sem plano, não os adotar: conciliar
  manualmente a proveniência. A hora final é o último marcador, não
  uma transação atómica de três nomes.
- O plano repete dados **locais** do relatório: aplicar as mesmas
  permissões e retenção, nunca publicar planos reais, logs ou dados
  privados. O plano é imutável e mantém-se para retoma; a limpeza de
  temporários privados não faz parte deste protocolo.
- O algoritmo pressupõe diretórios locais confiáveis, escritores
  cooperantes, hard links e lease do chamador. Não protege contra um
  escritor hostil, adulteração, troca de diretórios concorrente,
  filesystem remoto, falha física ou perda de energia; não prova
  durabilidade após reboot. Os leitores têm de verificar a cadeia,
  especialmente se faltar o último marcador.
- Próximo gate: testar o mesmo percurso em NTFS isolado, com o
  intérprete local e recursos/lease confirmados, depois adaptar uma
  cópia de staging do driver real e ensaiar retoma/verificação.
  Não mudar a cadência, substituir gates, remover locks ou alterar
  serviços. Nenhum deploy, merge ou alteração de produção. Rollback da
  experiência: manter o driver anterior e não importar o helper.

O exercício técnico reutilizável é distinguir atomicidade por ficheiro
de retoma por conjunto: congelar a intenção, encadear hashes e recuperar
somente quando a proveniência e bytes do prefixo forem comprováveis.
Contraexemplo: recomputar o timestamp durante a retoma muda o SHA da
auditoria, quebra a ligação da hora e deve ser recusado.
