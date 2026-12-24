# SenseNova Decision — dependência NVML do build CUDA portátil

Experiência isolada, sem alterações de produção.

A compilação do upstream fixado `757d60d89cd1759679ca64eee1ab281520644e58` com CUDA 12.9.1/SM75 passou o kernel de smoke, mas parou em `ggml-cuda.cu` (60/328), C1083: `nvml.h` ausente. O upstream usa tipos e assinaturas NVML e carrega a DLL do driver dinamicamente; o erro é de cabeçalho, não uma prova de incompatibilidade da GPU. Não se alterou o código do upstream, o driver, o PATH global, nem se copiou a DLL de outro sistema.

O manifesto oficial [redistrib_12.9.1.json](https://developer.download.nvidia.com/compute/cuda/redist/redistrib_12.9.1.json) identifica `cuda_nvml_dev` Windows x86_64 12.9.79. SHA-256 do manifesto observado: `8335301010b0023ee1ff61eb11e2600ca62002d76780de4089011ad77e0c7630`. Arquivo oficial de 144955 bytes, SHA-256 `1894b70c5487a739c740929263fa3fbca80e53790647abc02b74eac024b97be8`. O único payload integrado no toolkit isolado foi `include/nvml.h`, 703863 bytes, SHA-256 `5a9ed049520b02354b74280f3a1e83b27292cf9f7958beb227461c0bc8676b99`. A licença CUDA Toolkit permanece no arquivo local; nenhum ficheiro NVIDIA é redistribuído aqui.

## Validação

- 11/11 regressões Python (Linux x86_64, Python 3.12.16): integridade e tamanho, membro único, caminho de extração não arbitrário, idempotência, conflito e race sem sobrescrever, symlink.
- WINDOWS, MSVC 17.14.47, C++17 `/Zs`: o mesmo probe de declarações (sem link ou GPU), include antes vazio vs include oficial, C1083 / exit 2 → exit 0. 3,563 s vs 3,422 s incluindo inicialização do ambiente; estes tempos não são benchmark de desempenho do modelo.
- A instalação foi aditiva sob locks existentes, sem substituir ficheiros, com leitura e confirmação SHA-256. A primeira tentativa do probe falhou no quoting do cmd; corrigiu-se o launcher temporário antes da comparação válida.
- Compilação do target completo ainda por retomar: a disponibilidade momentânea do lease não assegura que se mantenha livre. Não declarar o executável instalado ou inferência concluída.

## Reproduzir

`python -B -m unittest -v test_stage_nvml.py` (testes sintéticos, sem rede).

A função `stage(profile)` exige um perfil isolado já preparado, sem build ativo e sob locks autorizados; verifica a revisão e extrai somente o membro exato. O staging real usou as funções verificadas e o controlo de locks local. Não executar como rotina automática. Em developer prompt MSVC x64, comparar `cl /nologo /Zs /std:c++17 /I<include-vazio> probe.cpp` e `cl /nologo /Zs /std:c++17 /I<include-do-toolkit-isolado> probe.cpp` (aspas nos caminhos quando necessário). Nenhum executável é produzido. Se houver outro NVML global, a baseline pode não reproduzir e não deve ser contabilizada como ganho.

Rollback: se o cabeçalho tiver sido criado exclusivamente por esta experiência, sem alterações posteriores e com a SHA-256 acima, removê-lo apenas quando nenhuma compilação estiver ativa e os locks permitirem. Manter o ZIP para reprodução ou remover a cópia nova verificável do arquivo, sem alterar componentes anteriores. O manifesto original do toolkit não foi reescrito; a nova dependência tem evidência separada.

Próximo: retomar incrementalmente o mesmo target CUDA SM75 com dois threads e prioridade reduzida sob gates existentes; validar código de saída e binário, depois Q4 + mmproj com lease e margem de GPU. Não inferir qualidade, latência ou integração NEBU/GRID de um probe de compilação.
