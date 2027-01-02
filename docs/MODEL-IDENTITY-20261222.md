# Identidade local de modelos Ollama antes da avaliação

Hipótese: a identidade de um modelo não pode ser inferida do nome do tag
ou de um ficheiro presente. A comparação ingénua do SHA256 do manifesto
exterior com o digest reportado pelo motor também pode falhar legitimamente:
foram observados dois manifests locais com uma última camada que referencia
o manifesto de distribuição original, cujo digest coincide com o motor.

O verificador experimental aceita um manifesto directo ou esse formato
de invólucro, apenas quando a referência interna tem o digest esperado,
os descritores da configuração e das camadas coincidem exactamente, e
cada blob referido tem tamanho e SHA256 correctos. Recusa referências
fora do armazenamento, invólucros recursivos, metadados ambíguos,
alterações detectadas durante a leitura e conteúdo ausente ou corrompido.
O chamador deve possuir o lease existente e fornecer um guard cooperativo
de recursos e prioridade, obter o digest do tag exacto pelo motor antes e
depois da leitura e voltar a validar a identidade e recursos antes da
inferência. Não é uma garantia contra mudanças posteriores no disco.

Referência documental: <https://github.com/ollama/ollama/blob/main/docs/api.md#list-local-models>.
O formato de invólucro foi confirmado empiricamente na instalação local;
não se presume que todas as versões do Ollama o utilizem.

Resultados de 22/12/2026:
- 12 testes sintéticos passaram em Python independente, Windows e Linux.
  Incluem comparação ingénua rejeitada no caso válido, manifesto directo,
  corrupção com tamanho idêntico, divergência entre invólucro e manifesto,
  ficheiro em falta, alteração do tag e interrupção pelo guard.
- Em dois tags locais, o SHA256 exterior diferia do digest retornado pelo
  motor. Os dois manifests internos foram confirmados por SHA256,
  com igualdade de configuração e descritores. Não se confundiu esta
  observação com a leitura integral dos pesos.
- Qwen2.5-Coder 7B: verificação integral e guardada de 5 blobs,
  4 683 087 561 bytes, completada em 26,703 s no Windows; tag/API
  reconfirmados após leitura. Llama 3.1 8B: verificação integral pendente
  após limite de tempo e lease indisponível na tentativa seguinte.
- Nenhuma inferência, treino ou promoção. Não há resultado de precisão
  nem comparação de latência entre modelos. Não se descarregou nada.
- Testes Linux directos em staging; não representam job despachado pelo GRID.

Próximo passo: finalizar a verificação de todos os blobs do Llama sob lease
e recursos reais, sem repetir o Qwen já verificado excepto para revalidação
necessária de identidade. Comparar ambos no holdout congelado e no mesmo
motor/percurso/parâmetros, distinguindo cold/warm e eventuais retomadas.
O benchmark pode ainda ser adiado por prioridade interactiva, memória ou
lease. Código experimental, sem integração automática no coordenador.
