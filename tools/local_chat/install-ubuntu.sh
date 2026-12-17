#!/usr/bin/env bash
# Guided Ubuntu desktop/server installation, default network setup includes Tailscale.
set -euo pipefail
umask 077
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
base="$PWD"; mode=desktop; online=1; connect=1
for arg in "$@"; do case "$arg" in --server) mode=server;; --offline) online=0;connect=0;; --no-connect) connect=0;; *) echo "Opção desconhecida: $arg";exit 2;; esac; done
[[ $(uname -s) = Linux ]] || { echo "Executar no Ubuntu, não no Mac.";exit 2; }
[[ $EUID -ne 0 ]] || { echo "Executa como utilizador normal, não como root.";exit 2; }
. /etc/os-release
[[ "${ID:-}" = ubuntu ]] || { echo "Este instalador foi preparado para Ubuntu.";exit 2; }
sha256sum -c SHA256SUMS
available=$(df -Pk "$HOME" | awk 'END{print $4}')
[[ $available -ge 27000832 ]] || { echo "São necessários 25 GiB livres + margem de instalação.";exit 2; }
echo "ORACLE STUDIO + MATRIX GRID | Modo: $mode"
if (( online )); then
  echo "Instalação de dependências Ubuntu e Tailscale oficial; requer Internet e sudo."
  sudo -v
  sudo apt-get update
  packages=(git python3 ca-certificates curl)
  [[ "$mode" = desktop ]] && packages+=(python3-tk)
  sudo apt-get install -y --no-install-recommends "${packages[@]}"
  if ! command -v tailscale >/dev/null; then
    tmp=$(mktemp -d)
    trap 'rm -rf -- "$tmp"' EXIT
    curl --proto '=https' --tlsv1.2 -fsSL https://tailscale.com/install.sh -o "$tmp/tailscale-install.sh"
    # Download official vendor installer rather than piping into a shell.
    sh "$tmp/tailscale-install.sh"
  fi
else
  echo "Offline: não serão instalados pacotes nem iniciado Tailscale."
fi
command -v git >/dev/null && command -v python3 >/dev/null || { echo "Instala git e python3 primeiro.";exit 2; }
python3 -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ necessário"'
if [[ "$mode" = desktop ]]; then python3 -c 'import tkinter' || { echo "Instala python3-tk primeiro.";exit 2; }; fi
root="$HOME/.local/share/oracle-community/ORACLE-MATRIX-GRID"
expected=$(git bundle list-heads "$base/ORACLE-MATRIX-GRID.bundle" refs/heads/main | awk '{print $1}')
[[ "$expected" =~ ^[0-9a-f]{40,64}$ ]] || { echo "Bundle inválido.";exit 2; }
if [[ -e "$root" || -L "$root" ]]; then
  [[ ! -L "$root" && -d "$root/.git" && $(git -C "$root" rev-parse HEAD) = "$expected" && -z $(git -C "$root" status --porcelain) ]] || { echo "Instalação existente diferente preservada: $root";exit 2; }
else
  mkdir -p "$(dirname "$root")"
  git clone --branch main -- "$base/ORACLE-MATRIX-GRID.bundle" "$root"
fi
[[ "$expected" = "$(git -C "$root" rev-parse HEAD)" ]] || exit 2
if [[ "$mode" = desktop ]]; then python3 -B "$root/tools/local_chat/install_linux_studio.py"; fi
python3 -B "$root/tools/local_chat/linux_grid_studio.py" --audit
if (( online && connect )); then
  if ! tailscale ip -4 >/dev/null 2>&1; then
    echo "Autentica este computador na tua conta Tailscale quando aparecer o endereço de início de sessão."
    sudo tailscale up
  fi
  tailscale ip -4 || echo "Autenticação pendente, não há nó ligado."
fi
echo "Instalação concluída do código: $expected"
echo "Aplicações: menu Ubuntu → ORACLE Studio Chat / MATRIX GRID Studio (modo desktop)."
echo "O agente MATRIX GRID não foi inscrito nem iniciado; requer CA, chave individual e autorização."
