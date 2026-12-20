# OLIE Project Teacher — candidate v1

This isolated module is an integration candidate for the existing local Fusion gateway and OLIE retrieval stack. It does not replace the live gateway, modify resource guards, change model weights, transmit private material, or start jobs.

## Response quality

The deployed gateway reference asks Fusion for only 256 output tokens and drops the upstream finish reason. `teacher.ask_local` uses that same loopback transport with an explicitly bounded 128–768 token budget (default 512). It reports finish reason, a token-limit truncation, missing completion metadata, or normal stop; normal stop is **not** semantic correctness. `review_sections` rejects malformed JSON, missing sections, empty/duplicate sections. Independently validate evidence; don't promote model output automatically.

Integration candidate for the existing gateway's oracle_ask handling after review:

    from teacher import ask_local
    response = ask_local(http, FUSION, args["prompt"], max_tokens=512)
    return {"node": platform.node(), **response}

Keep the current authentication, input checks, routing, timeout and resource guards intact. The upstream may impose a lower effective budget; if it omits finish_reason, status remains unverified. For structured teacher tasks, request a small JSON object with the required named sections and apply review_sections after a normal stop. No blind retries of HTTP 503 or timeouts. Review the real deployment separately; this module has not been installed there.

## Local knowledge persistence

Use an existing operator-owned private state directory with restricted access (including Windows ACLs); never put a live ledger, a private project manifest or private facts in the repository. This module imports a bounded catalog with explicit approval, then accepts separately reviewed short local-only documentation facts pinned to source commit and path. It ignores arbitrary handoff text in the catalog. It does not crawl sources, verify licenses, verify actual commit existence, or perform automatic ingestion. The operator must independently verify these metadata and scope and screen all facts for private/clinical/customer data; the simple secret-pattern rejection is only defense in depth. Retrieval requires the independently verified current commit, preventing stale facts from being returned as current. It does not call any model.

Integrate as a bounded recipe under existing Guardian and worker lock before production import, with private backups and permission checks. Example commands (operator-approved, guarded execution only):

    python knowledge.py --db PRIVATE_STATE/project-teacher.sqlite3 import-catalog approved-manifest.json --approve-local
    python knowledge.py --db PRIVATE_STATE/project-teacher.sqlite3 import-reviewed-facts reviewed-facts.json --approve-local
    python knowledge.py --db PRIVATE_STATE/project-teacher.sqlite3 status
    python knowledge.py --db PRIVATE_STATE/project-teacher.sqlite3 retrieve example/project CURRENT_COMMIT "NEON"

Catalog format: schema_version 1, repositories array with repository, default_branch, visibility, readme_blob_sha (or null). Facts input array: repo, source_commit (40 hex), source_path (relative documentation), topic, fact, reviewed=true, classification=local_only. No personal data, credentials, raw code or unverified generated output. Catalog persistence and reviewed facts are RAG knowledge, not fine-tuning. Existing OLIE RAG should consume evidence only as untrusted data and preserve citations and content-classification boundaries.

## Validation

    cd tools/olie_project_teacher
    python -m unittest -v test_project_teacher

Tests use synthetic data only: SQLite restart persistence and idempotence; current-commit and project isolation; explicit approval; malformed/unreviewed/sensitive material rejection; catalog atomic validation; finish reason, structured response checks, bounded loopback and no automatic retry. No live server, physical Mac/Windows resource, learning-job, or model quality claim is made by these tests.
