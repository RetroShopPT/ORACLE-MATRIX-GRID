"""Experimental, explicit V42 parent/child comparison; no promotion."""
import argparse
import sys
from pathlib import Path


def resource_check(root):
    # Existing shared GPU worker lease held by caller. HF model loading does
    # not call Ollama or alter its resident models. Preserve interactive headroom.
    import psutil
    from independent_eval44 import Deferred, gpu, priority, interactive_busy
    priority(root)
    t, free, util = gpu()
    if (t >= 65 or free < 6200 or util > 10 or
            psutil.virtual_memory().available < 6*1024**3 or interactive_busy(root)):
        raise Deferred("extra_hf_headroom_gate")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("stage",type=Path)
    p.add_argument("child")
    p.add_argument("expected")
    p.add_argument("--wait",type=int,choices=(0,15,30,45),default=15)
    p.add_argument("--question",required=True,help="Local reviewed knowledge query")
    a=p.parse_args()
    root=a.root.resolve()
    stage=a.stage.resolve()
    sys.path[:0]=[str(stage),str(root/"oracle-fusion"),str(root/"oracle-fusion/fusion20-eval44")]
    from prepare_v42 import lineage_for_evaluate
    from audit_inherited import evaluate
    evaluate(root,stage,a.child,a.expected,a.wait,
        verify_fn=lineage_for_evaluate,
        previous_report=root/"oracle-fusion/evolution-lab/v42-independent-stage-20261221T17/result.json",
        family_ids=tuple(range(1,11)),review_question=a.question,preload_check=resource_check)


if __name__=="__main__":
    main()
