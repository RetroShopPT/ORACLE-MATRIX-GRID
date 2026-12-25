# 25-12-2026 — alternativa de dependências OpenFrogNano (metadados)

Hipótese única: existe um conjunto alternativo de dependências de conversão, CPU-only, CPython 3.12 Windows AMD64, que evita os avisos de versão observados no conjunto fixado do conversor? O checkpoint anterior corrigiu a verificação de snapshot Windows. Não executar conversor nem descarregar artefactos até clearance.

## Evidência comparável

Consulta única OSV de 56 coordenadas públicas distintas, deduplicando os dois conjuntos e incluindo versões públicas e locais CPU. O conjunto original permanece intacto. A ausência de correspondências no índice não demonstra ausência de vulnerabilidades ou confiança no publisher.

| Medida | Original | Alternativo |
|---|---:|---:|
| Pacotes | 28 | 48 |
| Coordenadas consultadas | 29 | 49 |
| Pacotes com avisos OSV | 4 | 0 |
| IDs de avisos (incluem aliases) | 18 | 0 |
| Desvios dos requisitos diretos upstream | 0 | 3 |

Alternativo verificado em metadados: torch 2.16.0+cpu (índice oficial PyTorch), transformers 5.27.1, protobuf 7.37.1, setuptools 84.2.1, numpy 2.2.6, gguf 0.19.0, sentencepiece 0.2.3. As versões não são propostas de atualização em produção. São um ponto de partida experimental: a alternativa altera os requisitos upstream de torch, transformers e protobuf, incluindo versões maiores. O aumento de 28 para 48 dependências aumenta a superfície de revisão e não implica melhor eficiência. Qualificar também a origem dos transitivos novos (incluindo httpx2, httpcore2 e kernels), sem presumir equivalência apenas pelo nome.

49 visitas do resolvedor, 144 pedidos de índice/sidecar, 35 861 613 bytes, 17,453 s. Todos os 48 tags e hashes de metadados verificados no alvo; revalidação com packaging vendorizado pelo pip: 72 requisitos ativos, 682 decisões de markers, zero divergências. 38/48 declarações elegíveis apenas para eventual verificação de artefactos; 10/48 bloqueadas para revisão de licença (ver JSON), sem aprovação jurídica. Nenhum wheel descarregado ou verificado em bytes. A consulta OSV pareada adicional levou 0,563 s. Não comparar latência com o motor Morpheus.

Testes: 82/82 Windows antes da verificação independente, 88/88 depois; 81 testes independentes aprovados, 3 nativos Windows saltados. A primeira execução independente do novo teste falhou por misturar objetos Tag do packaging vendorizado e normal; corrigida a separação dos conjuntos de tags antes da reexecução. Apenas scripts novos em staging, sem alterar perfil estável/venv/locks/gates. Não há comprovação de compatibilidade do conversor, de conversão GGUF, inferência nem aprendizagem.

## Próxima hipótese

Qualificar origem/licenças dos transitivos e ler o conversor Qwen3_5TextModel fixado para identificar APIs usadas e compatibilidade com as versões alternativas, antes de qualquer corpo de wheel/peso. Se as diferenças de API tornam a conversão impraticável, considerar outra revisão oficial pinada ou variante mínima verificável, sem ignorar avisos. Somente depois de verificação integral e recursos/lease, construir smoke sintético isolado, mantendo guardas de entrada durante o consumo.

Fontes de metadados: https://pypi.org/simple/ , https://download.pytorch.org/whl/cpu/torch/ , https://api.osv.dev/v1/querybatch . O JSON deste ciclo contém exclusivamente coordenadas, hashes e evidência pública/sintética. Nenhuma licença aprovada por automatismo, nenhum dado privado divulgado.
