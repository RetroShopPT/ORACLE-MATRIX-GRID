# MATRIX GRID 2.0 local delivery experiment

Windows, 20 December 2026. Place the verified upstream NATS Server 2.15.4
Windows binary alongside grid_lab.py and install nats-py 2.17.0 into deps.
Run with Python 3.12 without -O. No production service or private input required.
The script starts its own authenticated loopback broker with temporary file
storage, uses a durable pull consumer and removes the lab after the test.

12 synthetic square jobs, 13 deliveries, one redelivery after client disconnect
between SQLite commit and acknowledgment. One duplicate publication suppressed.
12 unique correct results, zero pending messages. The extra delivery demonstrates
why effects need their own idempotency key. SQLite uniqueness protects these
local writes only. This does not guarantee exactly-once computation or validate
broker restart, persistent deployment, or real cross-node failover.

Five standalone placement assertions prefer Windows and defer Mac fallback
without confirmed AC power. Placement is simulated and not connected to the
broker. Next: test two competing clients with node-specific queues, bounded
leases and stale-result rejection before authorized remote testing.
