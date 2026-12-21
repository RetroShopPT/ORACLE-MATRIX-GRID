"""Rollback only the known installed candidate under the worker lock."""
from install import HERE,DIR,ROOT,sha,replace,lock

def main():
    worker=DIR/"specialist_worker_v1.py"
    mod=DIR/"output_diagnostics.py"
    backup=DIR/"specialist_worker_v1.py.pre-output-diagnostics"
    with lock(ROOT/"xld/worker.lock"):
        old=backup.read_bytes()
        new=(HERE/"candidate.py").read_bytes()
        code=(HERE/"output_diagnostics.py").read_bytes()
        if sha(old)!=(HERE/"tested-before.sha256").read_text("ascii").strip():
            raise ValueError("backup drift")
        if worker.read_bytes()!=new or mod.read_bytes()!=code:
            raise ValueError("intervening changes")
        replace(worker,old)
        # Keep the new helper and original backup for evidence. It is not
        # imported by the restored worker. This also avoids removing a module
        # from a previously started Python process.
        print("restored",sha(worker.read_bytes()))

if __name__=="__main__":
    main()
