#!/usr/bin/env bash
# Dedicated Ubuntu compute node. Run as the normal user with one sudo approval.
set -Eeuo pipefail
export LC_ALL=C
[[ $(id -u) != 0 ]] || { echo "Run as your regular user"; exit 1; }
. /etc/os-release
[[ "${ID:-}" == ubuntu ]] || exit 1
[[ $(df -Pk / | awk 'NR==2 {print $4}') -ge $((30*1024*1024)) ]] || { echo "Disk reserve insufficient"; exit 1; }
systemctl is-active --quiet ssh
systemctl is-active --quiet tailscaled
if pgrep -x 'cc1|cc1plus|clang|clang\+\+|ninja|verilator|yosys|ghdl|llama-cli' >/dev/null; then
    echo "Compute job active. Retry later."; exit 1
fi
echo "Authorise system maintenance (sudo) on this terminal."
sudo -v
sudo apt-get update
sudo apt-get -y upgrade
sudo apt-get install -y --no-install-recommends llama.cpp
sudo systemctl enable ssh tailscaled
sudo systemctl set-default multi-user.target
echo "Next boot target:"
systemctl get-default
echo "SSH and Tailscale stay active; no reboot or desktop package removal."
command -v llama-cli
llama-cli --version
df -h /
