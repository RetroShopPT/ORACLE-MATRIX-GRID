# OLIE 4.6 — NEO68K integer translation and CCR

This adds a separate translation and differential lab to the existing 4.5 installation. It specializes a fixed table to unsigned C and compiles that intermediate code to AArch64. The table contains 100 **opcode variants**, counting widths and immediate counts. The original 4.5 assembly checks remain active. This lab does not replace a production CPU engine.

* 24 binary variants (ADD, SUB, CMP, AND, OR, EOR, ADDX and MOVE at three widths)
* 12 unary variants (NOT, NEG, CLR and TST)
* 48 shifts and rotates (ASR/ASL, LSR/LSL, ROR/ROL and ROXR/ROXL, three widths, counts 1 and 8)
* 12 ADDQ/SUBQ variants, SWAP, two EXT variants and MOVEQ #-1

The ABI takes D0, D1 and input CCR and returns D0 and XNZVC. Source registers are inputs. Musashi also checks for expected PC advancement and D1 preservation in the reference run. No guest memory translation, cycle validation, MMU, exceptions, other addressing modes or 68060 differential claim. Each of five Musashi profiles (68000/010/020/030/040) runs 128 examples per opcode, covering all 32 initial CCR combinations. Only the 68000 reference rows enter the training bank to avoid repeating the same samples across CPU profiles.

## Local deployment

Install translate46.py, check46.py, projects46.py and jobs46.py beside the v4.5 scripts. The Mac uses the existing pinned C19 Musashi and NC27 sources. Windows uses a lab46 directory alongside the scripts. Use the existing LLVM-MinGW and OSS CAD Suite paths in the scripts. In lab46/musashi use kstenerud/Musashi commit 313ebf1bd9f4d0d93341eb5ce21fd8a119e9dbdd (Windows checkout). Install unicorn==2.1.4 into lab46/vendor with uv pip install --target and the worker interpreter. Place advanced_codes.c and advanced_codes.h from RetroShopPT/AmigaRecompKit branch integration/neochipset-nc27, neo-chipset directory, in lab46 with the original [Minimig-AGA barrel shifter](https://github.com/MiSTer-LLAPI/Minimig-AGA_MiSTer/blob/7034adf2c44cef84b2a980ebb5091cd07860d5b5/rtl/agnus_blitter_barrelshifter.v). Source digests are checked locally. Do not commit generated vectors, private project files or binaries.

Run jobs46.py. Windows executes AArch64 .text under Unicorn with general-register-only compilation and rejects unresolved relocations. Mac executes native code. Run negative46.py to verify a flipped ASL overflow flag is rejected in a temporary build. Compare the sha values in report46.json for cross-platform reproducibility. These are local reports. The v4.4 sync schema stays unchanged.

The independent project job validates 1–8 bitplanes, invalid input handling and 32768 pixel indices. Mac includes the NEON path, the AROS preflight reserve and an isolated SwiftUI host build. Windows runs the two barrel shifter directions, 16 shift counts and 256 data pairs under Icarus. These checks do not boot the guest, simulate the whole FPGA or install the app.

Register launch46.py on macOS and schedule46.ps1 on Windows once. The hourly tasks run on logged-in sessions and honor PAUSE. Inspect report46.json and projects46.json separately. On Windows run test46.py then install46.py once with a fresh passing differential and the pinned specialist worker. Keep the .before46 backup. Rollback requires reviewing the cursor when restoring an older scheduler.

One CCR slot precedes every four existing slots. 128 fixed batches recur with 80/10/10 train, validation and test examples each. No prompt overlaps within that rotation. Repeated holdouts are monitoring data. A failed, stale (three hours) or mismatched vector report skips the CCR slot. Validation regression halves the CCR learning rate from 0.00005 to a floor of 0.000025. The production model remains untouched.

When the most recent CCR validation score stagnates or declines, 20 of the 80 training prompts ask for one flag each (four per flag). Full-CCR validation and test prompts stay unchanged. The mode has a distinct adapter fingerprint. Improvement disables the extra practice. No test score enters this decision.
