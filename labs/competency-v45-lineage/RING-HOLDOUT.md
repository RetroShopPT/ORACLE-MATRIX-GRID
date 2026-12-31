# Avaliação de buffers circulares em ARM64

O ensaio isola o cálculo de espaço livre com uma posição reservada. Os índices de leitura e escrita são posições modulares. Quando coincidem, o buffer está vazio. Quando o avanço da escrita alcançaria a leitura, está cheio. A [documentação do kernel Linux](https://docs.kernel.org/core-api/circular-buffers.html) descreve esta convenção. Não se modelam acessos concorrentes.

## Preparação

Executar `python3 -B -m unittest discover` e `python3 -B bench_ring_holdout.py` nesta pasta com Python 3 e um compilador C11 disponível como `cc`. O programa C conta os incrementos de cursor permitidos. A rotina Python calcula a ocupação por diferença dos índices reduzidos. Os dois percursos coincidiram nos 65 280 vetores, com SHA-256 `ba5acc64cef437e0682fea4f3218f5b47de64e6e3ae9c8062a87a87a509e3b48` sobre as linhas ASCII terminadas em LF.

Em ambiente isolado, fornecer a `freeze(paths, pins, c_digest)` os dois caminhos privados por ordem de geração, os respetivos SHA-256 verificados separadamente e a referência C. A verificação cobre os 12 000 exercícios de anéis dos dois bancos v42, em todos os domínios e repartições. A chave conserva a capacidade e ambos os índices reduzidos. Perfis com o mesmo espaço disponível podem representar estados diferentes.

O seletor mantém oito níveis de ocupação em cada uma das oito capacidades entre 32 e 4096. Se uma combinação estiver exposta, procura outra no mesmo grupo. Recusa um grupo esgotado. Guarda o manifesto apenas em área local de avaliação, fora do treino. Fixa `fingerprint(manifest)` num registo independente antes de pedir previsões. Com um banco novo ou alterado, revalidar a exposição antes da utilização. A separação cobre apenas os bancos verificados e a definição de estado acima. A distribuição dos operandos sintéticos difere da interna.

## Atribuição por resposta

Gerar os pedidos com `requests_for(manifest, pin, mode)`. Para cada modo, associar a resposta ao identificador do pedido fora do modelo e entregar pares de identificador e resposta a `score(manifest, pin, mode, responses)`. O modo `direct` pede o número de posições livres. O modo `steps` pede leitura reduzida, escrita reduzida, ocupação e posições livres. Comparar a última resposta em ambos e, em separado, a primeira divergência por passo. Os pedidos em falta contam no denominador. Identificadores duplicados ou desconhecidos invalidam a execução.

No ensaio de diagnóstico, alterou-se um único campo por resposta em 64 respostas sintéticas. A verificação exclusiva do resultado final detetou 16 erros. A verificação por etapas localizou os 64 erros e distinguiu 48 resultados finais certos com passos incorretos. O ensaio mede a capacidade do avaliador em erros construídos. Nenhum modelo foi avaliado. Comparações futuras exigem os mesmos casos, motor, parâmetros, limites e revisão de base, com latência e identificação separadas por percurso.

## Resultado medido em 31 de dezembro de 2026

A seleção inicial de 64 perguntas com índices fora da gama original ainda repetia quatro estados efetivos dos bancos conhecidos. A exclusão por capacidade e índices modulares reduziu a contagem de 4 para 0 em 64, mantendo os mesmos grupos. A leitura abrangeu 4 705 estados distintos em 12 000 registos de anéis. O manifesto de avaliação ficou reservado localmente. Estes resultados dizem respeito à construção do teste.
