# Oracle Windows evaluation and SSD overlay

Run sources51.py once with internet access for the pinned AMALIA pt_exams and PORTULAN GLUE-PTPT evaluation files, plus metadata only for vAmigaTS and RTLLM. Never execute archive contents. No benchmark material is for training or redistribution. eval51.py MODEL uses the isolated loopback CPU instance on port 11441. Eight short balanced multiple-choice questions are a smoke test only. Report elapsed time and load separately.

Run cache51.py alongside the existing research-v4 modules to copy verified Gemma blobs to the user SSD cache. switch51.ps1 targets the existing Morpheus-CPU5 launcher, preserving serve5.before51. To restore when idle, stop the dedicated CPU instance, restore that file as serve5.py and start the existing task. serve51.py and task51.ps1 are for isolated local evaluation. Leave the existing GPU router unchanged.

direct51.py checks the known provider layout before associating AUTO with the Windows gateway and preserving explicit MLX choices on the Mac. It reuses existing authentication data in place. Use --rollback to revert that mapping before changing providers. Reload the model list to refresh client caches. Private machine data, model weights, exam texts and live configuration are excluded.
