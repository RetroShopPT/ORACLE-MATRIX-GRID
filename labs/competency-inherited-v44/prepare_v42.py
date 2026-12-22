"""Read-only local v42 ancestry and holdout qualification.

Run in an isolated stage next to copies of independent42.py/reference42.c.
All seeds, rows, model outputs and paths stay local. No training or routing.
"""
import hashlib
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from lineage import sha
from multigeneration import verify_chain, verified_exclusions, read_pinned_report
from audit_inherited import read, digest, save


def projection(prompt, old_key, cross_key):
    """Cover v42 field extraction and normalize discarded merge bits.
    Also bridge known alternate MOVE.B question forms across curricula.
    """
    s = re.sub(r"^(M68K|MC68000|ARM64|C|CPP|VERILOG|PYTHON|SWIFT|LOGIC): ", "", prompt)
    m = re.fullmatch(r"Extract bits (\d+)\.\.(\d+) inclusive of (\d+) \(LSB=0\)\.", s)
    if m:
        hi, n, x = map(int, m.groups())
        if not (hi == n+3 and 0 <= n <= 28 and 0 <= x < 2**32):
            return None
        return (0, n, (x >> n) & 15)
    m = re.fullmatch(r"Replace bits (\d+)\.\.(\d+) of (\d+) with low nibble of (\d+) \(LSB=0\)\.", s)
    if m:
        hi, n, x, b = map(int, m.groups())
        if not (hi == n+3 and 0 <= n <= 28 and 0 <= x < 2**32 and 0 <= b < 2**32):
            return None
        return (4, x & ~(15 << n), n, b & 15)
    k = cross_key({"prompt": prompt})
    if k is not None and k[:2] == ("m68k", "move.b-full"):
        return (10, *k[2:])
    return old_key(prompt)


def batch_from_bank(report, raw, rows, batch_digest):
    if hashlib.sha256(raw).hexdigest() != report["bank_sha256"]:
        raise ValueError("unverified bank")
    shard = report["continuous_shard"]
    b = rows[100*shard:100*(shard+1)]
    if len(b) != 100 or any(r["domain"] != "m68k" for r in b):
        raise ValueError("unexpected batch domain or size")
    splits = {s: [r for r in b if r["split"] == s]
              for s in ("train", "validation", "test")}
    ids = {s: hashlib.sha256(json.dumps(sorted(r["id"] for r in rs),
                        separators=(",", ":")).encode()).hexdigest() for s, rs in splits.items()}
    if ids != report["batch_split_sha256"] or batch_digest(splits) != report["batch_sha256"]:
        raise ValueError("batch fingerprint mismatch")
    return splits


def lineage_for_evaluate(runs, child, expected, revision, previous):
    result = verify_chain(runs, child, expected, revision, previous,
                          evaluation_scope="v42_project_traces")
    result["parent"] = result["chain"][1]["run"]
    result["child"] = child
    return result


def prompt_rows(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("prompt"), str):
            yield {"prompt": obj["prompt"]}
        for v in obj.values():
            if isinstance(v, (dict, list)):
                yield from prompt_rows(v)
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, (dict, list)):
                yield from prompt_rows(v)


def move_tuple_keys(data):
    """Known evaluation-only (x,y,shift) rows; conservatively exclude MOVE.B."""
    keys = set()
    for row in data:
        if (not isinstance(row, list) or len(row) != 3 or
            any(type(v) is not int for v in row) or
            not 0 <= row[0] < 2**32 or not 0 <= row[1] < 2**32):
            raise ValueError("invalid prior MOVE tuple")
        x, y, _ = row
        keys.add((10, x & 0xffffff00, y & 255))
    return keys


def prepare(root, here, child, expected, seed, *, wait=15):
    from independent42 import sample, key as old_key, normalized, cur, worker
    from independent_eval44 import REV, admission, priority
    from operand_overlap import digest as batch_digest, operand_key
    lab = root/"oracle-fusion/evolution-lab"
    runs = root/"olie-specialist-c68k-arm64-v1/runs"
    old = read(lab/"v42-independent-stage-20261221T17/result.json")
    priority(root)
    with admission(root, wait=wait) as (info, began):
        # Same actual input to original default and new explicit allowlisted scope.
        try:
            verify_chain(runs, child, expected, REV, old)
        except ValueError as e:
            baseline = str(e)
        else:
            raise ValueError("baseline unexpectedly accepted v42")
        if baseline != "unsupported experiment provenance":
            raise ValueError("unexpected baseline failure")
        line = lineage_for_evaluate(runs, child, expected, REV, old)
        root_report = read_pinned_report(runs/line["root"]/"report.json",
                                         line["chain"][-1]["report_sha256"])
        path = runs.parent/"curriculum42"/f"bank-{root_report['curriculum_generation']:06}.jsonl"
        raw = path.read_bytes()
        rows = [json.loads(r) for r in raw.splitlines()]
        project = lambda r: projection(r["prompt"], old_key, operand_key)
        actual, lineage_keys = verified_exclusions(runs, line,
            lambda report: batch_from_bank(report, raw, rows, batch_digest), project)
        if len(actual) != 100*len(line["chain"]):
            raise ValueError("incomplete lineage")
        # Previous independent audit: reproduce and PIN before any inference.
        prior_rows, prior_meta = sample(root_report)
        if digest(prior_rows) != old["holdout_sha256"]:
            raise ValueError("previous holdout fingerprint mismatch")
        if len(prior_rows) != 20:
            raise ValueError("prior holdout size")
        bank_keys = {k for r in rows if (k:=project(r)) is not None}
        bank_exact = {normalized(r["prompt"]) for r in rows}
        practice = []
        practice_manifest = []
        for fp in sorted(lab.glob("*-practice.json")):
            pack = read(fp)
            if pack.get("practice_only") is not True:
                raise ValueError("unverified practice pack")
            practice += pack["rows"]
            practice_manifest.append({"name":fp.name,"rows":len(pack["rows"]),"sha256":sha(fp)})
        practice_keys = {k for r in practice if (k:=project(r)) is not None}
        practice_exact = {normalized(r["prompt"]) for r in practice}
        prior_keys = {project(r) for r in prior_rows}
        if None in prior_keys:
            raise ValueError("unrecognized previous holdout")
        # Local-only previously frozen evaluation rows, not generated outputs.
        other = []
        other_manifest = []
        for fp in sorted(set(lab.glob("**/evaluation-only.json")) |
                         set(lab.glob("**/holdout-evaluation-only.json")) |
                         set(lab.glob("**/holdout-only.json"))):
            if here in fp.parents:
                continue
            data = list(prompt_rows(read(fp)))
            other.extend(data)
            other_manifest.append({"file":fp.parent.name+"/"+fp.name,"rows":len(data),"sha256":sha(fp)})
        other_keys = {k for r in other if (k:=project(r)) is not None}
        tuple_keys=set()
        for dirname in ("competency-move-byte-20261221T21m", "competency-move-short-20261221T22"):
            fp=lab/dirname/"evaluation-only.json"
            if fp.is_file():
                tuple_keys |= move_tuple_keys(read(fp)["rows"])
        other_keys |= tuple_keys
        other_exact = {normalized(r["prompt"]) for r in other}
        # Regression from prior verified holdout, keeping only disjoint cases.
        regression = [r for r in prior_rows if project(r) not in lineage_keys|practice_keys
                      and normalized(r["prompt"]) not in practice_exact]
        if len(regression) < 10:
            raise ValueError("insufficient previous regression cases")
        # Frozen prior regression family IDs derive from projection; the previous
        # exact holdout's C references have been freshly rechecked by sample().
        reg_cases = [(project(r)[0],) for r in regression]
        reject = bank_keys|practice_keys|prior_keys|other_keys|lineage_keys
        reject_exact=bank_exact|practice_exact|other_exact|{normalized(r["prompt"]) for r in prior_rows}
        novel, cases = [], []
        rng = random.Random(seed)
        for family in range(1,11):
            nadded=0
            for _ in range(4000):
                x=rng.randrange(200000,10000000);b=rng.randrange(65536)
                n=rng.randint(10,12) if family==9 else rng.randint(1,4)
                q,a=cur.problem(family,x,b,n) if family<10 else cur.native("m68k",x,b,n)
                row={"prompt":"M68K: "+q,"answer":str(a)}
                key=project(row)
                if key is None:
                    raise ValueError("unrecognized new item")
                if key in reject or normalized(row["prompt"]) in reject_exact:
                    continue
                reject.add(key);reject_exact.add(normalized(row["prompt"]))
                novel.append(row);cases.append((family,x,b,n));nadded+=1
                if nadded==2:break
            if nadded!=2:
                raise ValueError("insufficient disjoint competence cases")
        if len({project(r) for r in novel+regression}) != len(novel+regression):
            raise ValueError("evaluation collision")
        priority(root)
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            exe=Path(tmp)/"ref.exe"
            subprocess.run([worker.cc,"-std=c11","-Wall","-Werror",here/"reference42.c","-o",exe],
                           check=True,timeout=20)
            ref=subprocess.check_output([exe],input="".join("%d %d %d %d\n"%c for c in cases).encode(),timeout=8).decode().splitlines()
        if ref != [r["answer"] for r in novel]:
            raise ValueError("C reference mismatch")
        obj=dict(scope="evaluation_only",admitted=False,lineage=line,
            novel=novel,regression=regression,novel_cases=cases,regression_cases=reg_cases,
            novel_sha256=digest(novel),regression_sha256=digest(regression),
            previous_holdout_sha256=digest(prior_rows),lineage_rows=len(actual),
            lineage_unique_keys=len(lineage_keys),baseline=baseline,bank_rows=len(rows),
            bank_recognized=sum(project(r) is not None for r in rows),
            practice_rows=len(practice),practice_recognized=sum(project(r) is not None for r in practice),
            practice_manifest=practice_manifest,other_evaluation_rows=len(other),
            other_evaluation_recognized=sum(project(r) is not None for r in other),
            extra_move_tuple_keys=len(tuple_keys),
            other_manifest=other_manifest,c_reference=len(novel)+len(regression),
            old_regression_kept=len(regression),old_regression_excluded=len(prior_rows)-len(regression),
            novel_exact_hits=0,novel_projected_hits=0,training=False,promoted=False,
            admission=info)
        save(here/"evaluation-only.json",obj)
    print(json.dumps({k:v for k,v in obj.items() if k not in ("novel","regression","novel_cases","regression_cases","practice_manifest","other_manifest")}),flush=True)
