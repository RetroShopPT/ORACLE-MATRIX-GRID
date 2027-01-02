#!/usr/bin/env python3
"""Oracle cost-aware routing preview. Plans only: no API, billing, or ledger mutation."""
import argparse
import json
import coordinator as coord
import oracle_multi_ai as multi

ROLES=("coding","planning","research","review","creative","general")
PREF={
 "coding":("meta","claude","openai","grok","gemini"),
 "planning":("openai","claude","meta","gemini","grok"),
 "research":("grok","gemini","openai","meta","claude"),
 "review":("claude","meta","openai","gemini","grok"),
 "creative":("openai","gemini","meta","claude","grok"),
 "general":tuple(multi.PROVIDERS),
}
ZERO={provider:0 for provider in multi.PROVIDERS}

def plan(role,*,local_state,configured,approved_cloud=False,reviewed_public=False,
         daily_call_limits=None,daily_calls=None):
    if role not in ROLES: raise ValueError("invalid_role")
    if local_state not in ("ready","deferred","unavailable"): raise ValueError("invalid_local_state")
    limits=ZERO if daily_call_limits is None else daily_call_limits
    calls=ZERO if daily_calls is None else daily_calls
    for table in (limits,calls):
        if set(table)-set(multi.PROVIDERS) or any(type(v) is not int or v<0 for v in table.values()):
            raise ValueError("invalid_quota")
    if local_state=="ready":
        return {"role":role,"choice":"oracle_local","reason":"local_first","external_calls":0,"executed":False}
    if not approved_cloud or not reviewed_public:
        return {"role":role,"choice":None,"reason":"cloud_disabled_or_private","external_calls":0,"executed":False}
    ranks={n:i for i,n in enumerate(PREF[role])}
    pool=[n for n in multi.PROVIDERS if configured.get(n) is True and limits.get(n,0)>calls.get(n,0)]
    if not pool:
        return {"role":role,"choice":None,"reason":"no_approved_available_quota","external_calls":0,"executed":False}
    chosen=min(pool,key=lambda n:(calls.get(n,0)/limits[n],ranks[n]))
    return {"role":role,"choice":chosen,"reason":"least_used_approved_call_share",
            "external_calls":0,"executed":False,"requires_live_operator_gate":True,
            "note":"A call quota is not a monetary cap; enforce vendor-side limits before activation."}

def current_plan(role):
    status=coord.status()
    local="ready" if status["local_router"].get("status")=="ready" else "unavailable"
    configured={n:bool(p.get("key_present") and p.get("model_configured")) for n,p in status["cloud"].items()}
    # Operator's current authorization: all provider budgets zero, no paid calls.
    return plan(role,local_state=local,configured=configured)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("role",choices=ROLES)
    print(json.dumps(current_plan(p.parse_args().role),indent=2))
