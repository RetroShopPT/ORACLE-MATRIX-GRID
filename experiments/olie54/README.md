# OLIE 5.4 Windows decoder pilot

Requires installed v5.3 (PR #14), trusted Faithful native sources and Windows toolchain. Deploy files under olie54 beside olie53. Provide local Musashi at olie-technical-v21/lab46/musashi (tested m68kdasm.c SHA256 97451EB69C2D761E49B6007EBB9FA7CAF79E260D8F3BAED3CF95A08C38B50451) and dirkwhoffmann/Moira at vendor/Moira revision 990e3d574a12bfed5d8c8a7868ca9afb371a2824. No third-party code bundled. Run prepare.py with the deployment venv on setup and when refreshing these references. Run check54.py --force --suite then install.py once. This extends the v53 limited scheduled task. PAUSE in olie54 skips the extension. Restore worker.pre54 after checking for later changes to uninstall. Changed target header or trace triggers checks, unchanged inputs recheck after 24h. Generated code is experimental only.

M68000 Musashi raw disassembly with zero extension words and Moira instruction metadata agree for all 65536 patterns per classifier. This checks decoding only. Synthesized masks are repaired using the reference classification itself. No held-out accuracy claim. MUL and DIV tested together in a temporary project copy. CTest 4/4 baseline and 4/4 candidate.

Clang -O2, non-inlined isolated calls, shuffled uniform opcode set repeated 32 times per sample, 11 samples with alternating order after warmup. Windows median ns/call, original to candidate, two runs.

|Class|Initial errors|Final errors|Run A|Run B|
|---|---:|---:|---|---|
|MUL|176|0|3.638 to 2.867|3.547 to 2.764|
|DIV|176|0|3.774 to 2.839|3.588 to 2.777|
|EXG|320|0|2.833 to 2.874|2.756 to 2.752|
|CMPM|64|0|2.510 to 2.472|2.430 to 2.422|

Raw samples stay in local results.json. No emulator throughput claim or automatic production promotion.