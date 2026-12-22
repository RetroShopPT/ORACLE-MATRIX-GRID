"""Validate continuation-only HTTP pair evidence; no I/O, inference or scheduler changes."""
from pair_evidence import qualify

def verify(prior, current, native_rows, candidate_rows):
    """Prior and current aggregate metadata are local-only.
    The caller independently checks file hashes, manifest integrity and log provenance.
    Failed, interrupted and unattempted cases never count as model errors.
    """
    for key in ("holdout_sha256","gateway_sha256"):
        expected=prior.get(key)
        if (not isinstance(expected,str) or len(expected)!=64
                or any(c not in "0123456789abcdef" for c in expected)
                or current.get(key)!=expected):
            raise ValueError("identity mismatch: "+key)
    indices=prior.get("subset_indices")
    if not isinstance(indices,list) or not indices or current.get("subset_indices")!=indices:
        raise ValueError("subset changed")
    for record in (prior,current):
        for key in ("training","promoted","production_changed"):
            if record.get(key) is not False:
                raise ValueError("unsafe execution metadata: "+key)
    if prior.get("native_route_complete") is True or prior.get("baseline_rows"):
        raise ValueError("prior native evidence must be resumed by explicit missing-index manifest")
    if prior.get("candidate_json",{}).get("n") != prior.get("candidate_json",{}).get("exact"):
        raise ValueError("prior transport incomplete")
    if not prior.get("candidate_json",{}).get("n"):
        raise ValueError("prior transport missing")
    if current.get("baseline_rows") != native_rows:
        raise ValueError("baseline journal disagrees")
    n_indices={r.get("i") for r in native_rows}
    for row in candidate_rows:
        if row.get("i") not in n_indices or row.get("exact") is not True or row.get("finish")!="stop":
            raise ValueError("unqualified deterministic completion")
    result=qualify(indices,native_rows,candidate_rows)
    if bool(current.get("native_route_complete")) != result["complete"]:
        raise ValueError("completion disagrees with journals")
    return result
