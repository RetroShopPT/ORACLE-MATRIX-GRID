# OpenFrogNano: isolated runtime archive staging

The prior metadata preflight identified official llama.cpp b13368 Windows CUDA 12.4 archive pins. The next qualification checks bytes and extraction before the executable may be considered for a device probe.

## Measured evidence (2026-12-24)

Identical 24 synthetic archive decisions: size-only reference 2/24; SHA-256 + bounded path validation 24/24. This deliberately adversarial fixture is a validation test, not a population error rate, model accuracy or performance claim. Five of five unittest groups passed both in independent Python 3.12 and on Windows. The first Windows run passed 23/24 archive decisions because the fixture writer silently normalized a backslash; the revised test injects the raw separator into the ZIP headers and both platforms then pass. Other tests cover verified cache reuse, mocked download corruption/interruptions, URL restrictions, expansion limits, path conflicts, no overwrite and lock preservation.

No network download or real extraction/execution was performed in this cycle: existing resource gate unavailable. No GPU inference, runtime compatibility result, model download, promotion or production changes. The test only qualifies the staging helper.

## Use and rollback

Run `python -m unittest -v test_stage_runtime` in the directory. `python stage_runtime.py PROFILE` consumes already downloaded pinned ZIPs only. To fetch, an authorized caller must call `stage(profile, fetch=True, allowed=gate)` using the existing resource policy (the callback must be inexpensive, revalidate periodically and fail closed). No scheduler is installed. No overrides or automatic lock recovery; an existing profile lock or destination requires inspection. A deployment owner must preflight storage, resource and ownership policies and inspect the resulting executable before executing it under the existing inference lease. Only use an isolated trusted profile; this is not a general-purpose archive extractor for untrusted callers. ZIPs that collide by case or contain duplicate paths are intentionally rejected, even if a future official package includes them. Reevaluate that case rather than silently overwrite.

New staging files can be removed from the isolated profile after review; no existing runtime, models, production paths or global configuration are modified. Actual official archive contents, binary compatibility, CUDA device probe and inference remain pending.

Sources: [pinned runtime release](https://github.com/ggml-org/llama.cpp/releases/tag/b13368), [stable release](https://github.com/ggml-org/llama.cpp/releases/tag/v1.2.0).
