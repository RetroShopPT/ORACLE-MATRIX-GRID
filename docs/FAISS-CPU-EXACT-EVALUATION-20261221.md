# FAISS CPU — avaliação isolada (2026-12-21)

**Decisão:** instalado como candidato CPU isolado no LINUX-01; não substituir pesquisa do Oracle nem alterar produção. Sem GPU, sem novos serviços, sem acesso a documentos empresariais. A instalação de wheels via PyPI oficial foi verificada por SHA-256 contra a metadata do PyPI, `pip check` passou, e o import reportou FAISS 1.16.1 / NumPy 2.5.5 / AVX2. Python 3.14.4, Intel Core i3-10105 x86_64. Instalação isolada ~185 MiB, total com índices sintéticos ~274 MiB; pico RSS observado ~283 MiB (Linux ru_maxrss em KiB).

## Benchmark

Mesmos vetores sintéticos normalizados FP32 de dimensão 384, RNG fixo, 64 queries independentes por tamanho, três repetições, top-5. NumPy produto interno + argpartition + sort, versus FAISS IndexFlatIP. Uma thread por motor, alternância da ordem, aquecimento, sem latência de serviço/embedding ou construção no tempo da query. Medidas de uma execução, sem intervalo de confiança. Nenhum caso usado para treino.

| N | NumPy P50 ms | FAISS P50 ms | Razão P50 | NumPy P95 ms | FAISS P95 ms | NumPy P99 ms | FAISS P99 ms |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20 | 0.016523 | 0.012328 | 1.340 | 0.020709 | 0.016089 | 0.023951 | 0.025578 |
| 1 000 | 0.104434 | 0.101395 | 1.030 | 0.271928 | 0.266533 | 0.440397 | 0.307347 |
| 10 000 | 1.712864 | 1.684458 | 1.017 | 2.272636 | 2.284480 | 2.427939 | 2.434167 |
| 50 000 | 8.335831 | 8.080344 | 1.032 | 9.259640 | 8.948187 | 9.670555 | 9.464887 |

256 configurações de query (64 por tamanho), 768 comparações (repetições não são novas queries), 768/768 top-5 idênticos na mesma ordem, recall@5 de 1.0; diferença máxima de score 2.99e-8. 32/32 controlos de vizinho conhecido, 32/32 queries de recarga idênticas. Construção 50k: 49.23 ms; ficheiro índice 76 800 045 bytes. P95/P99 nem sempre melhoram (10k e P99 20). A vantagem perto de 1–3% em coleções maiores é pequena e não demonstrou melhoria significativa do percurso real. A redução absoluta a 20 é cerca de 4 microssegundos. Não confundir recall de vetores com precisão semântica ou qualidade dos pesos.

## Reproduzir

Num venv separado, Python 3.14 Linux x86_64, com os wheels verificados:
```sh
python3 -m venv ./faiss-lab-venv
./faiss-lab-venv/bin/python -m pip install --only-binary=:all: --require-hashes -r labs/faiss/requirements-linux-cp314.txt
./faiss-lab-venv/bin/python -m pip check
./faiss-lab-venv/bin/python labs/faiss/benchmark_faiss_exact.py --output ./synthetic-run
```
Não usar Python -O; asserts são gates. Carregar apenas índices criados e verificados localmente, nunca ficheiros FAISS não confiáveis. Referência oficial: [FAISS install](https://github.com/facebookresearch/faiss/blob/main/INSTALL.md), [index selection](https://github.com/facebookresearch/faiss/wiki/guidelines-to-choose-an-index).

SHA-256 benchmark: `d1065e8b234d3ef1280329d66d0ed8f7c9e1f1114aca27014f428b8a4e96e6ed`; relatório: `48c85e0415cee6b34ae84795eb1ecbcd7c31c9b8992809acf691fafbd44cc8e2`. Artefactos binários e dados não publicados.

Próximo passo: avaliar HNSW/IVF com recall contra IndexFlatIP e conjunto independente, depois recuperação semântica de corpus técnico autorizado por repo+commit e filtro estrito antes da pesquisa. Comparar lexical atual, vetorial e híbrida com cobertura, falsos positivos, P50/P95/P99 end-to-end incluindo embedding, memória e latência por nó. Nunca permitir recuperação de outro commit, contaminação de holdout ou publicação de dados. Só avançar da experiência após vantagem demonstrada e rollback. Nenhum novo treino, promoção ou versão.
