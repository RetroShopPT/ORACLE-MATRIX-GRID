# ORACLE MATRIX GRID — Qwen3 4B official GGUF
1. No Windows autorizado com 64 GB, extrair a pasta e abrir Instalar-Qwen3-4B.cmd. Requer Python 3.10+ com Tcl/Tk; não exige PowerShell nem administrador.
2. Escolher uma pasta local num volume NTFS e confirmar o download. Reserva mínima de 25 GiB no volume escolhido e na unidade de sistema, com margem adicional.
3. A ferramenta descarrega somente os pesos públicos oficiais Qwen3-4B-Q4_K_M.gguf do repositório Qwen/Qwen3-4B-GGUF (Apache 2.0), fixados por revisão, dimensão, SHA-256. Não envia código privado e não instala serviços.
4. O modelo fica pronto para a futura configuração do runtime llama.cpp CUDA. O runtime não é instalado e nenhuma inferência ou treino é executado por este pacote. Para escolher binários CUDA compatíveis, é necessária a auditoria do GPU e do driver.
5. O instalador preserva ficheiros existentes e descarta apenas o próprio fragmento temporário após erro. O disco deve suportar hard links (NTFS).
6. Estado: testado em fixtures de instalação, ainda não executado fisicamente no servidor Windows.
