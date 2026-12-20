# OLIE Conversation Learning — RIC-64 experimental candidate

Extends the existing Project Teacher ledger with a **separate review queue**.
No ChatGPT crawler, live gateway changes, job dispatch, network sync, raw chat
storage, or model training. The repository is public; do not commit live state,
actual summaries, credentials, personal/customer material or exports.

Under an existing private, access-controlled state directory and existing
Guardian/worker-lock policy, an operator may explicitly approve sanitized short
notes. Use an opaque local chat reference, ISO date, known repository, short
topic, summary, and one kind: decision, reported, question or exercise.
The input must be a JSON array with exactly those six fields. Example synthetic
record:

```json
[{"repo":"example/engine","topic":"timing","summary":"Match reference bus cycles.","kind":"decision","source_ref":"chat:synthetic1","observed_date":"2026-12-20"}]
```

With a pre-existing, approved project catalog, run from this directory:

```sh
python conversation.py --db PRIVATE_STATE/project-teacher.sqlite3 stage APPROVED_NOTES.json --approve-local
python conversation.py --db PRIVATE_STATE/project-teacher.sqlite3 status
python conversation.py --db PRIVATE_STATE/project-teacher.sqlite3 review
```

Stage uses one bounded transaction. Repeated normalized notes deduplicate;
distinct sources retain provenance. A potential contradiction is flagged for
review, not resolved automatically. Secret/contact heuristics are deliberately
conservative and incomplete; the operator must screen content independently.
Do not pass raw chats or private documents. Review output is local-only.

Qualify only with an independently reviewed existing project fact whose
repository, topic, and summary exactly match the candidate. A teacher model
answer, even structurally correct, is never sufficient. Existing catalog and
fact admission rules apply; verify actual commit/source truth independently.
A linked note is not a training example or a current-commit assertion.

```sh
python conversation.py --db PRIVATE_STATE/project-teacher.sqlite3 qualify CANDIDATE_ID FACT_ID --approve-local
python conversation.py --db PRIVATE_STATE/project-teacher.sqlite3 inventory
```

Inventory returns reviewed evidence IDs and a deterministic digest for local
comparison; it transfers no content. It is not authentication, a synchronization
transport or permission to share local-only material. Comparison across authorized
hosts must use existing private authenticated transport and scope/permission review.
Actual host deployment, bridge integration, scheduler/Guardian admission,
an independently verified real review, and cross-host content synchronization
remain pending.

Validation: 10 new synthetic tests plus 8 existing Project Teacher tests passed
in a Python 3.12.16 isolated Linux workspace (18/18). No Windows/Mac deployment
or live data was tested. No production promotion. Context7 CPython sqlite3
transaction and parameter binding documentation consulted.

```sh
python -m unittest -v test_project_teacher test_conversation
```
