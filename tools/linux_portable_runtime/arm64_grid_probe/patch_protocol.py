from pathlib import Path
import sys
p=Path(sys.argv[1])
s=p.read_text(encoding="utf-8")
def replace(old,new):
    global s
    if s.count(old)!=1: raise RuntimeError("patch precondition: "+old[:100])
    s=s.replace(old,new)
replace('KINDS = {"hash_probe", "compile_probe", "olie_dataset_probe"}','KINDS = {"hash_probe", "compile_probe", "olie_dataset_probe", "arm64_block47_probe"}\nARM64_DIGEST = "f18efc6d71b29af241ddf48963eb12f46b46f4f24aee9c115dec2b6075049b81"')
replace('if node not in NODES or kind not in KINDS: raise Rejected("unknown node or task")','if node not in NODES or kind not in KINDS or (kind=="arm64_block47_probe" and node!="linux-01"): raise Rejected("unknown node or task")')
replace('kind not in {"hash_probe","olie_dataset_probe"}:', 'kind not in {"hash_probe","olie_dataset_probe","arm64_block47_probe"}:')
replace('if kind=="olie_dataset_probe" and node=="pi-01":continue','if kind=="olie_dataset_probe" and node=="pi-01":continue\n            if kind=="arm64_block47_probe" and node!="linux-01":continue')
replace('def expected(kind):\n    if kind=="hash_probe":','def expected(kind):\n    if kind=="arm64_block47_probe":return ARM64_DIGEST\n    if kind=="hash_probe":')
replace('if kind!="compile_probe": return result("ok",expected(kind))','''if kind=="arm64_block47_probe":
        if os.name!="posix" or compiler is None:return result("blocked")
        try:
            # Printing remains higher priority; do not start if a queue is active.
            printing=subprocess.run(["/usr/bin/lpstat","-o"],capture_output=True,timeout=3,check=True)
            if printing.stdout.strip():return result("blocked")
            from grid_arm64_probe import run_fixed
            digest=run_fixed(compiler,work)
            if digest!=ARM64_DIGEST:return result("failed")
            return result("ok",digest)
        except (OSError,ValueError,RuntimeError,subprocess.SubprocessError):return result("failed")
    if kind!="compile_probe": return result("ok",expected(kind))''')
replace('choices=["hash_probe","olie_dataset_probe"],required=True','choices=["hash_probe","olie_dataset_probe","arm64_block47_probe"],required=True')
compile(s,str(p),"exec")
p.write_text(s,encoding="utf-8",newline="\n")
