"""Run from a staging directory beside oracle_routing_v1, after the tests."""
import sys
import hashlib
from pathlib import Path
import tempfile
import os

here = Path(__file__).resolve().parent
pkg = here.parent / "oracle_routing_v1"
bridge = pkg / "bridge.py"
target = pkg / "olie_div.py"
backup = pkg / "bridge.pre-div-word"
marker = b"    computed=lookup52(question) or lookup(question) or exact(question)"
change = b"    from .olie_div import lookup_div\n    computed=lookup_div(question) or lookup52(question) or lookup(question) or exact(question)"


def write(path, data):
    with tempfile.NamedTemporaryFile(dir=pkg, delete=False) as f:
        f.write(data)
    os.replace(f.name, path)


def main():
    before = bridge.read_bytes()
    if sys.argv[1:] == ["rollback"]:
        old = backup.read_bytes()
        if before != old.replace(marker, change):
            raise RuntimeError("intervening edit")
        write(bridge, old)
        return
    if len(sys.argv) != 2 or hashlib.sha256(before).hexdigest() != sys.argv[1].lower():
        raise RuntimeError("supply reviewed bridge SHA256")
    if before.count(marker) != 1 or target.exists() or backup.exists():
        raise RuntimeError("unexpected deployment")
    module = (here / target.name).read_bytes()
    compile(module, str(target), "exec")
    new = before.replace(marker, change)
    compile(new, str(bridge), "exec")
    with backup.open("xb") as f:
        f.write(before)
    with target.open("xb") as f:
        f.write(module)
    sys.path.insert(0, str(pkg.parent))
    from oracle_routing_v1 import bridge as live
    ns = dict(vars(live))
    exec(compile(new, str(bridge), "exec"), ns)
    for q, route in [
        ("MC68000 CCR com overflow na DIVS", "olie-div-word"),
        ("68000 DIVU.W src=2 dst=7", "olie-div-word"),
        ("M68K ADD.B src=1 dst=127", "olie50-ccr"),
        ("Escreve uma função em C para calcular o carry de uma soma de dois uint32_t.", "olie52-c"),
        ("O que é a CPU?", None),
    ]:
        answer = ns["ask"](None, "", q)
        if not answer["complete"] or (route and answer["route"] != route):
            raise RuntimeError(q)
        if route != "olie-div-word" and live.ask(None, "", q)["answer"] != answer["answer"]:
            raise RuntimeError("changed answer")
    if before != bridge.read_bytes():
        raise RuntimeError("concurrent edit")
    write(bridge, new)
    print("bridge smoke 5/5", hashlib.sha256(bridge.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
