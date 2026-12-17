# Ubuntu Studio Community — experimental
On an authorized Ubuntu desktop with Git and Python 3.10+ including Tk:
```sh
git clone https://github.com/RetroShopPT/ORACLE-MATRIX-GRID.git
cd ORACLE-MATRIX-GRID
python3 -B tools/local_chat/install_linux_studio.py
```
If Tk or Git is missing, install the distribution packages git and python3-tk using Ubuntu's normal package manager, with your permission. The installer does not install dependencies, start services, download models or alter the network. The desktop entry uses the original Studio icon. Run the scripts directly if using a desktop environment without menu integration. A separate writable data drive or internet download is recommended; do not modify bootable Ubuntu media.

ORACLE Studio Chat: select Preparar RAG; index is session-memory only and reads committed Markdown from the public checkout. Experimental CPU generation is available only through the explicitly configured local llama-cli and GGUF, with offline flag, 128-token cap and resource guard. No real-model validation yet; no MLX weights, embedding or cloud requests. MATRIX GRID Studio: read-only local hardware audit (CPU/memory/disk/tools and NVIDIA metadata if available). CLI audit: python3 tools/local_chat/linux_grid_studio.py --audit. No node enrolment, keys or background worker started. The existing experimental Python worker supports linux-01; follow tools/matrix_grid_worker/README-PT.md with authorized node key, verified TLS certificate and Tailscale address. No credentials in this package. Physical Ubuntu GUI, GPU inference and distributed execution remain unvalidated.

For the portable checked release, follow [LEIA-ME-PRIMEIRO.md](LEIA-ME-PRIMEIRO.md). Tailscale is installed via the official vendor script in online mode; sign-in remains explicit. Ubuntu Server uses --server.
