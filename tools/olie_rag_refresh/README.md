# OLIE RAG Refresh — bounded local lexical learning
Refreshes only stale indexes for the three previously authorized local
documentation scopes (ORACLE, Example Project, Example Project B).
The existing lexical indexing routine is used under the existing ORACLE
worker lock. Before changes, a private SQLite checkpoint is created locally
to preserve the old semantic vectors. Current lexical indexes never reuse
vectors from previous commits; semantic regeneration remains explicitly
deferred until the original Guardian allows it.
The bounded I/O profile requires normal memory pressure, known swap below
6 GiB and growth no more than 128 MiB, load below half the logical cores,
observable absence of build processes, and at least 25.25 GiB free.
No heavy gate changes, no model loading, training, project source changes
or external transfer. Read-only checkout checks distinguish observed commit
from current commit. A private metadata-only ledger deduplicates successful
refreshes by project, commit and mode.
`python3 rag_refresh.py plan` and `python3 rag_refresh.py refresh`
`python3 -m unittest -v test_rag_refresh.py`
