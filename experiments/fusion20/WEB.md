# Opt-in CCR Web adapter

Run test_gateway20.py only as a separate process alongside fusion20.py and
gateway20.py in a child directory of the existing Windows oracle-fusion runtime.
The test imports the local research-v4 gateway and oracle_routing_v1 references,
sets Windows mode and binds an ephemeral loopback port. No service is changed.

The wrapper accepts only one standalone user question about X/N/Z/V/C in the
specified Portuguese form with the AUTO model and at least 128 tokens. Callers
must supply a pause/resource predicate and the reviewed fusion13.exact lookup.
History, system prompts, other fields and unrecognised questions use the
original handler. No remote dispatch or automatic activation.

20 December 2026: 5 prompts x 3 repeats x 2 streaming modes. Reference matches
0/30 on the original path with a stub fallback, 30/30 on the wrapped path.
Median streaming TTFT was 1.383 ms for the stub and 1.518 ms for the adapter
(15 observations each). This compares routing only. It demonstrates neither
a model speedup nor independent factual validation. Five controls passed:
disabled adapter, extended question, forwarded request rejection, system
prompt and history. Next: measure the real inference path and actual UI
message envelope before considering activation.