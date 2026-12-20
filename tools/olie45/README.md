# OLIE 4.5 — NEO68K and AArch64

Deploy on the existing 4.4 installations. Both sides need translate45.py and bridge45.py alongside sync44.py. Run bridge45.py once on each side to extend the existing exchange. The installer preserves sync44.before45. Restart the existing Mac sync agent and trigger the Windows memory task after the Mac checks finish. The existing peer configuration remains local.

## Apple Silicon checks

Deploy mac45.py, musashi45.py and launch45.py beside the Mac scripts. Create rtl45 there with these two files from the original MiSTer-LLAPI repositories, retaining their notices and licenses. No third-party RTL is redistributed here.

- https://raw.githubusercontent.com/MiSTer-LLAPI/Minimig-AGA_MiSTer/7034adf2c44cef84b2a980ebb5091cd07860d5b5/rtl/agnus_blitter_minterm.v
- https://raw.githubusercontent.com/MiSTer-LLAPI/NES_MiSTer/153f7f5877cecd36643c9663056297cbc3d2131a/sys/sigma_delta_dac.v

Local source paths and SHA-256 pins are in mac45.py and musashi45.py. Review changes before repinning. Run mac45.py with Python 3 and then register launch45.py once. The hourly per-user agent pt.retrobyte.olie45.checks uses Xcode command-line tools and Homebrew Icarus Verilog. AROS Mac HostPreflight checks ARM64 and the existing 20 GiB reserve. A low reserve or mismatched sources block a passing report. This does not boot AROS.

The translator covers ten fixed register opcodes in the common integer subset. It emits one ARM64 instruction for D0/W0 and D1/W1. Python checks 128 inputs per operation. Musashi executes 128 more per operation for 68000, 68010, 68020, 68030 and 68040. Check D0, unchanged D1 and PC advance. No 68060 differential profile, condition codes, memory side effects, timing, MMU or FPU qualification. These are translation checks, not complete NEO CPU engine runs.

The NeoChipset scalar and NEON Blitter paths, Minimig-AGA Agnus RTL and Python truth table must agree across all 256 minterms and 16 patterns. The NES tree's shared sigma-delta DAC is tested against an accumulator model for 4096 clocks after reset. Module simulations only. No synthesis, physical boards or ROMs.

## Windows

Install curriculum45.py, test45.py and install45.py alongside the worker. Verify checks45.json from the existing 15-minute sync. Run test45.py then install45.py once between runs. The worker installer requires the pinned 4.4 revision with rate44, and a passing Mac report under three hours old. Preserve specialist_worker_v1.before45 for rollback and review the cursor before restoring.

Out of 1200 slots, 400 are labelled m68k and 400 arm64 (300 of those are translation). The 900 old slots keep their order. The new 30000 examples use shared templates with multiple choice or numeric register results, 80/10/10 per batch. These test instruction selection and execution, not free-form code generation. Translation has a separate generation range and learning rate. Dedicated M68K validation feedback is unchanged. With fresh checks, 16 Verilog training rows per batch use Blitter vectors. Without them the base Verilog curriculum continues. No automatic production promotion. Both schedules require logged-in sessions.
