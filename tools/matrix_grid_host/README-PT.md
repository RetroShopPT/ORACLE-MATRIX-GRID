# MATRIX GRID M2 — Mac coordinator staging
The host module performs a local, read-only doctor and creates a single private
state directory only on explicit prepare. It uses the official installed
Tailscale app and local OpenSSL. It prints no IP, key or certificate content.
No server starts; no accounts, ACLs, firewall, routes or peers are modified.
The preparation gate requires more than 25 GiB plus 32 MiB on the state volume.

On Mac, with the coordinator sources in an isolated directory:
```sh
python3 grid_host.py doctor --state-dir "$HOME/Library/Application Support/ORACLE/MatrixGrid-M2-CA"
python3 grid_host.py prepare --state-dir "$HOME/Library/Application Support/ORACLE/MatrixGrid-M2-CA"
```
The second command is optional and creates two distinct node keys and a
local private CA and a 90-day CA-signed TLS certificate with the current Tailscale IPv4 SAN. Only ca-cert.pem is shared as a trust anchor; never distribute ca-key.pem or tls-key.pem.
Files are private (0600), state dir is 0700. Existing state is never replaced.
No node is enrolled. An earlier self-signed leaf staged in MatrixGrid-M2 failed trust verification on macOS and must not be used; it remains untouched. Do not copy the state directory to GitHub or Drive.
If the IP changes, stop and review certificate rotation; no automatic replacement.

Next: receive and validate audits, verify device ownership and Tailscale
connectivity, configure restricted ACLs and distribute only node-specific
keys and the public certificate through a protected channel. Then use the
M2 worker module to start an explicitly authorized test listener and a single
synthetic probe. Do not start a permanent service until tested across hosts.
An offline/outside-LAN node may be staged later; no task depends on it.
