# SenseNova Decision — projetor separado em worker experimental

**Âmbito:** ensaio independente da seleção de argumentos do binário C++, não inferência, instalação ou integração operacional.

O código upstream [OpenSenseNova/SenseNova-Decision](https://github.com/OpenSenseNova/SenseNova-Decision/tree/757d60d89cd1759679ca64eee1ab281520644e58) (Apache-2.0) em `src/llama.cpp/tools/server/sensenova-decision-infer.cpp` já suporta `MODEL.gguf MMPROJ.gguf` para uma única inferência, mas rejeita quatro argumentos (incluindo o executável). O modo `MODEL.gguf --worker` usa o próprio caminho do modelo como projetor. A distribuição Q4 tem pesos e projetor F16 separados. Assim, a invocação documentada de worker não permite selecionar explicitamente o projetor independente. Isto impede uma comparação controlada de inferência residente a partir dessa interface, não prova uma falha de carregamento nem uma diferença de latência.

O patch experimental, ainda não aplicado a qualquer instalação, conserva os três modos anteriores e acrescenta:
 
    sensenova-decision-infer MODEL.gguf MMPROJ.gguf --worker

A ajuda acompanha o modo novo. Modelos/projetores vazios, `--worker` como modelo ou repetido na posição do projetor e argumentos excedentes falham antes de inicializar o backend. O launcher upstream não foi alterado; a hipótese é exclusivamente sobre o binário nativo.

## Reproduzir sem GPU, modelos, Internet ou serviços

Com a fonte exata já obtida da revisão indicada, Python 3 e um compilador C++17 (GCC/Clang, driver GNU) e Git:

    python verify_split_worker.py /path/to/sensenova-decision-infer.cpp

A SHA-256 do ficheiro upstream é `03484d86909c33c2e8c177acf3ead14833a65a0538f9b81163fd6d60321e27e2`. O ensaio extrai as funções reais de ajuda e `main` e compila com stubs instrumentados das dependências; aplica o patch apenas numa pasta temporária, depois repete os mesmos casos. Verifica código de saída, fluxo stdout/stderr, modo e os caminhos transmitidos ao construtor. Os stubs não têm capacidade de inferência, execução de ações ou alteração de dados.

Resultado observado em Linux x86_64 de ensaio independente, GCC 14.2.0, Python 3.12.16: **10/15 → 15/15** casos conformes. O baseline falha nas duas invocações de worker com projetor separado (incluindo espaços nos caminhos), e aceita indevidamente modelo vazio, projetor vazio e `--worker` como modelo. Os restantes dez casos mantêm-se conformes. O teste não mede qualidade, carregamento, CUDA, VRAM ou latência do modelo; o tempo dos processos stub não é um indicador de inferência.

## Avaliação seguinte (após lease e capacidade reais)

1. Compilar e validar primeiro o binário oficial sem alterações. Executar os exemplos públicos de texto e imagem com os dois ficheiros explícitos, contexto limitado, sem expor serviços de rede.
2. Só depois de validar a hipótese no build real e se a medição de latência justificar, compilar o patch numa cópia descartável. Comparar a mesma revisão, quantização, projetor, hardware, contexto e entradas. Usar um subprocesso temporário e limitado, sem serviço de produção nem nova rotina.
3. Separar carga inicial, primeira resposta, pedidos residentes e conclusão; medir P50/P95 de cada fase, pico de memória e precisão/completude nos mesmos exemplos. Verificar timeout, erro, fim de stdin e saída limpa. Não promover modelos nem ativar alterações sem validação e aprovação aplicável.

Nenhum ganho de pesos ou qualidade do modelo é inferido. O código upstream original e a versão estável permanecem intactos.
