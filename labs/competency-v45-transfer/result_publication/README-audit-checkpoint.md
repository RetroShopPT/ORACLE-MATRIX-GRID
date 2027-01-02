# Validação do checkpoint após composição

Um objeto de progresso pode ser válido quando lido e tornar-se inválido
na composição do relatório, por exemplo, se um contador de um ciclo
substituir inadvertidamente o dicionário. A validação anterior à composição
não impede essa falha. A validação deve atuar na estrutura **a publicar**
e na leitura posterior, com as mesmas referências independentes.

O protótipo puro verifica o tipo de esquema, estrutura de experiência,
contador inteiro (exclui booleanos), limites e blocos completos, sequência
ordenada de SHA-256 de recibos sem duplicação, e a ponta confirmada.
Permite último bloco parcial apenas no estado terminal.
Não cria ficheiros, não adquire leases, não reconstrói o estado em falta;
o chamador continua responsável por ler e validar os recibos e as
referências sob as exclusões existentes. Guardar a evidência anterior,
não sobrescrever o histórico se o novo objeto falhar.

## Comparação sintética

`python -B -m unittest -q` e `python -OB -m unittest -q`: 5/5 em
cada execução. `python -B bench_audit_checkpoint.py`: 256 combinações de
oito mutações (incluindo substituição escalar), mais 16 controlos válidos
com contagens e recibos diferentes. Mesmas entradas e referências,
classificação esperada por construção, 15 repetições de tempo.
A referência reproduz a classe de falha: valida apenas o objeto anterior,
não o envelope final. Não é uma alegação de 255 erros reais.

| Métrica | Referência anterior | Validação final |
|---|---:|---:|
| Classificação correta | 17/272 | 272/272 |
| Aceitações indevidas | 255 | 0 |
| Rejeições indevidas | 0 | 0 |

Uma execução local isolada mediu P50 3,152 / 2,867 ms no lote de 272;
P95 (máximo de 15) 4,964 / 4,911 ms. Estes tempos são indicativos,
não comprovam ganho de latência no serviço. A validação continua efetiva
sob Python otimizado, porque não depende de assert para rejeitar dados.

Não confundir esta verificação com autenticidade criptográfica da origem:
o chamador fixa as referências e valida os bytes de origem. Não há
alteração de política, treino, promoção, merge, nem instalação ativa.

Validação independente adicional em Windows/Python 3.12: 5/5 testes,
272/272 classificações no candidato e 17/272 na referência, zero falsas
aceitações/rejeições no candidato. P50 6,351 / 4,156 ms e P95 7,436 / 4,644 ms
por lote (15 repetições), ambiente isolado. O controlo aplicado ao
envelope final aceitou um checkpoint coerente com 11 recibos relidos e
rejeitou aquele com o campo escalar. Nenhuma evidência privada incluída
neste repositório, e nenhuma alteração ao coordenador ativo.
