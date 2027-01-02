# Transferência emparelhada — SUB.L, ARM64 (dados)

A hipótese experimental é distinguir a capacidade de calcular uma subtração
de 32 bits da consistência entre duas ordens dos operandos, sem confundir
a saída da ferramenta determinística com aprendizagem do modelo.

- Mantendo apenas o resultado de dados, `SUB.L D1,D0` corresponde a
  `sub w0,w0,w1` com D0/D1 mapeados a W0/W1: (D0 − D1) módulo 2^32.
  Não se afirma equivalência de CCR, memória, exceções nem temporização.
- Exemplo: 3 − 5 = 4294967294 (unsigned); 5 − 3 = 2.
- A soma modular de resultados de ordens inversas deve ser zero, mas isso
  não prova correção. Responder zero nas duas ordens também satisfaz
  a identidade. A auto-inversão de zero e 0x80000000 é outro caso-limite.
- O avaliador seleciona pares não vistos, excluindo ambas as ordens de
  cada par presente nas fontes fornecidas, e rejeita rótulos e metadados
  contraditórios. Mede acerto individual, acerto nos dois sentidos,
  consistência inversa, valores copiados dos operandos e respostas inválidas.
  Uma identidade satisfeita não conta como resposta correta.
- A cobertura de exclusão depende das fontes realmente fornecidas; não é
  uma garantia de ausência de contaminação por pré-treino ou outros bancos.
- Para comparar adaptadores, fixar revisão, quantização, prompts, tamanho
  do lote, parâmetros, método de extração e hardware; alternar a ordem,
  verificar origem/artefactos e medir tempos e consumo. O painel privado
  de avaliação não integra este commit nem é admitido no treino.

## Reprodução independente

`python -B -m unittest -v test_v45_subtract_transfer.py` (4 testes)
e repetir com `python -OB`, ambos aprovados. O programa `sub_ref.cpp`
compara o resultado C++20 da subtração unsigned com a soma do complemento
em largura alargada, truncada a 32 bits. Foram comparadas 192 propostas
e 49 controlos de fronteira com a referência Python: 241/241 sem divergência.
O protótipo valida o avaliador; não mede ganhos de qualidade, latência ou
transferência de pesos. A qualificação e a execução nos adaptadores locais
ficaram pendentes por ocupação dos leases do worker/coordenador. Não foi
alterado o treino, routing, modelos, gates ou qualquer processo de produção.
