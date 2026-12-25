"""Generate an isolated M2 claim-readiness candidate from reviewed source.

Refuses drift and existing output. Never edits the original, live queue, or
configuration. This is a staged proposal, not deployment or a new coordinator.
"""
import argparse
import hashlib
from pathlib import Path

PINS = {
    # Full deployed source reviewed 2026-12-25 and the exact protocol-only
    # snapshot (first 230 lines, UTF-8 LF) used for independent tests.
    "f2a52f2b2c55b3e5f61ef8200f879f93a5bc59d4b5e80eaa5c629ca7a368a39e",
    "faf9130fa1fd5862039a552e83707889289108c05b73920d607eb2183ef32d73",
}
ANCHOR = '''        if action=="claim":
            if payload!={}: raise Rejected("invalid claim")
'''
GUARD = '''            # Placement readiness may have changed since enqueue_auto.
            # Accept only this node's fresh, positive authenticated heartbeat.
            readiness=c.execute("SELECT seen,ready FROM heartbeats WHERE node=?",(node,)).fetchone()
            if (readiness is None or type(readiness[0]) is not int
                or type(readiness[1]) is not int or readiness[1]!=1
                or not 0<=now-readiness[0]<=60):
                return {"job":None}
'''


def generate(source: Path, destination: Path):
    original=source.read_bytes()
    if hashlib.sha256(original).hexdigest() not in PINS:
        raise ValueError("unreviewed M2 source")
    if source.resolve()==destination.resolve():
        raise ValueError("source and output must be separate")
    # Keep line-ending style and all other bytes unchanged.
    newline="\r\n" if b"\r\n" in original else "\n"
    old=ANCHOR.replace("\n",newline).encode()
    new=(ANCHOR+GUARD).replace("\n",newline).encode()
    if original.count(old)!=1:
        raise ValueError("claim anchor mismatch")
    result=original.replace(old,new,1)
    compile(result,str(destination),"exec")
    with destination.open("xb") as f:
        f.write(result)
    if destination.read_bytes()!=result:
        raise OSError("candidate readback mismatch")
    return hashlib.sha256(result).hexdigest()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("destination",type=Path)
    a=p.parse_args()
    print(generate(a.source,a.destination))
