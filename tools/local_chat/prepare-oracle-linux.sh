#!/usr/bin/env bash
# ORACLE MATRIX GRID - Ubuntu node prerequisites. Run as the normal user.
set -Eeuo pipefail
export LC_ALL=C
mode="${1:---install}"
if [[ "$mode" != --install && "$mode" != --check ]]; then
    echo "Usage: $0 [--check|--install]" >&2; exit 2
fi
if [[ "$(id -u)" -eq 0 ]]; then
    echo "Run as your regular Ubuntu user, not root." >&2; exit 1
fi
. /etc/os-release
[[ "${ID:-}" == ubuntu ]] || { echo "Ubuntu required"; exit 1; }
free_kib=$(df -Pk / | awk 'NR==2 {print $4}')
(( free_kib >= 30*1024*1024 )) || { echo "Less than 30 GiB free; installation deferred."; exit 1; }
packages=(build-essential gcc g++ clang llvm cmake ninja-build make pkg-config
    gdb lldb ccache git curl wget rsync unzip zip jq
    python3 python3-pip python3-venv python3-dev python3-tk sqlite3
    verilator iverilog ghdl yosys
    htop btop lm-sensors smartmontools sysstat iotop unattended-upgrades openssh-server)
check_packages() {
    local p candidate
    for p in "${packages[@]}"; do
        candidate="$(apt-cache policy "$p" | awk '/Candidate:/ {print $2; exit}')"
        [[ -n "$candidate" && "$candidate" != "(none)" ]] || { echo "Package unavailable: $p" >&2; return 1; }
    done
    apt-get -s --no-install-recommends install "${packages[@]}" | tail -8
}
echo "ORACLE MATRIX GRID - $PRETTY_NAME - $(hostname)"
echo "Disk available: $((free_kib/1024/1024)) GiB"
if [[ "$mode" == --check ]]; then check_packages; exit; fi
if pgrep -x 'cc1|cc1plus|clang|clang\+\+|ninja|verilator|yosys|ghdl|llama-cli' >/dev/null; then
    echo "Active compute processes detected. Retry after they finish."; exit 1
fi
command -v tailscale >/dev/null || { echo "Install and authorize Tailscale first."; exit 1; }
echo "One local sudo authorization on this SSH terminal is required."
sudo -v
sudo apt-get update
check_packages
sudo apt-get install -y --no-install-recommends "${packages[@]}"
if [[ "$(df -Pk / | awk 'NR==2 {print $4}')" -lt $((25*1024*1024)) ]]; then
    echo "Disk reserve below 25 GiB. Stopping."; exit 1
fi
policy=/etc/apt/apt.conf.d/99-oracle-no-reboot
desired='Unattended-Upgrade::Automatic-Reboot "false";'
if [[ -e "$policy" ]]; then
    [[ "$(cat "$policy")" == "$desired" ]] || { echo "Existing update policy preserved; manual review required."; exit 1; }
else
    printf '%s\n' "$desired" | sudo tee "$policy" >/dev/null
fi
sudo systemctl enable --now apt-daily.timer apt-daily-upgrade.timer
sudo systemctl enable --now ssh
echo "Installed tools:"
for p in gcc g++ clang cmake ninja python3 verilator iverilog ghdl yosys tailscale; do
    command -v "$p"
done
echo "Disk and RAM:"
df -h /
free -h
echo "PASS: prerequisite installation completed. No model downloads, no automatic reboot, no sudoers changes."
