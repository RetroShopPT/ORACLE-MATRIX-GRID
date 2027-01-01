"""Exercise the same plan, prior, receipt and independent destination masks."""
import tempfile
from pathlib import Path
from hourly_batch_replay import Conflict
from hourly_prefix_readback import inspect_batch_prefix
from hourly_verified_resume import verified_resume
from publish_once import publish_json_once
from test_hourly_batch_replay import fixture, START, ONE, digest


def compare():
    results = {}
    hours = [(START + i*ONE).strftime("%Y-%m-%dT%H") for i in range(89)]
    for fn in (inspect_batch_prefix, verified_resume):
        correct = unsafe = rejected = writes_on_invalid = 0
        with tempfile.TemporaryDirectory() as d:
            for mask in range(256):
                root = Path(d) / str(mask)
                path, plan, prior, entries, _ = fixture(root)
                for i, (p, obj) in enumerate(entries):
                    if mask & (1 << i):
                        publish_json_once(p, obj)
                for bit, index in ((64,4), (128,88)):
                    if mask & bit:
                        publish_json_once(root/"hourly-comparison"/(hours[index]+".json"), {})
                valid = mask < 64 and mask & (mask + 1) == 0
                before = set(root.rglob("*"))
                try:
                    fn(root, path, hours, expected_prior_sha256=prior,
                       expected_plan_sha256=digest(plan), receipt_claims={}, guard=lambda: None)
                except Conflict:
                    rejected += valid
                    correct += not valid
                else:
                    unsafe += not valid
                    correct += valid
                writes_on_invalid += not valid and set(root.rglob("*")) != before
        results[fn.__name__] = dict(correct=correct, unsafe=unsafe,
                                    rejected=rejected, writes_on_invalid=writes_on_invalid)
    return results


if __name__ == "__main__":
    print(compare())
