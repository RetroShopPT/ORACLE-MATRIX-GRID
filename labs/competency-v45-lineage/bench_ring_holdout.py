"""Offline diagnostic controls using an independently compiled C reference."""
import hashlib
import subprocess
import tempfile
from pathlib import Path
import ring_holdout as r


def run():
    with tempfile.TemporaryDirectory() as work:
        exe = Path(work)/"walk"
        subprocess.run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                        str(Path(__file__).with_name("ring_walk.c")), "-o", str(exe)],
                       check=True, timeout=30)
        raw = subprocess.check_output([str(exe)], timeout=15).replace(b"\r\n", b"\n")
    reference = hashlib.sha256(raw).hexdigest()
    r.check(r.verify_pool() == reference, "pool divergence")
    answers = {}
    for line in raw.splitlines():
        n, _, x, y, used, free = map(int, line.split())
        answers[n,x,y] = x,y,used,free
    r.check(len(answers) == 65280, "reference coverage")
    # Use a separate diagnostic set with different synthetic indices.
    cases = []
    replies = []
    target = {}
    for n in r.CAPACITIES:
        for i in range(8):
            x = i+3
            y = (x + (0,1,2,n//2-1,n//2,n//2+1,n-2,n-1)[i]) % n
            steps = list(answers[n,x,y])
            uid = r.fingerprint([n,x,y])
            cases.append(dict(id=uid,n=n,x=x,y=y))
            steps[i%4] += 1
            target[uid] = r.FIELDS[i%4]
            replies.append((uid, " ".join(map(str, steps))))
    m = dict(purpose="evaluation_only",cases=cases)
    result = r.score(m,r.fingerprint(m),"steps",replies)
    located = sum(row["first_error"] == target[row["id"]] for row in result["items"])
    print(dict(reference=reference, pool=len(answers), mutations=len(cases),
               final_only_detected=len(cases)-result["final_correct"], steps_located=located))
    r.check(located == 64 and result["final_correct"] == 48, "diagnostic regression")


if __name__ == "__main__":
    run()
