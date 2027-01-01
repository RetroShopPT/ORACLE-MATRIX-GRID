"""Read-only comparison of one new LSR receipt with an external checkpoint."""
import json

from lsr_pairs import require
from lsr_receipts import verify


def extension(xs, spec, receipts, *, prior_pins, prior_tip, new_pin, new_tip,
              plan_hash, batch):
    """Both old and new pins and tips must come from outside the receipt files.

    Verify the entire chain once. A verified row's previous field equals the
    computed tip of the preceding prefix. Check it against the retained tip.
    The extra decode is of the very same immutable bytes checked by verify,
    which has already rejected repeated keys, malformed rows and altered pins.
    """
    require(type(receipts) in (tuple, list) and type(prior_pins) in (tuple, list))
    require(1 <= len(prior_pins) < 30 and len(receipts) == len(prior_pins) + 1)
    require(type(prior_tip) is str)
    snapshot = tuple(receipts)
    result = verify(xs, spec, snapshot, pins=(*prior_pins, new_pin),
                    anchor=new_tip, plan_hash=plan_hash, batch=batch)
    last = json.loads(snapshot[-1].decode("utf-8-sig"))
    require(last["record"]["previous"] == prior_tip)
    return result
