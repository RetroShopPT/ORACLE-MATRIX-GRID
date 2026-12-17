"""Local specialist recommendation and strictly reviewed external fallback."""
import argparse,json
from advanced_curriculum import GROUPS
from mlx_specialists import REPORT
from olie import guardian
from mlx_lm_runtime import ready
def choose(language,data_class,kind,available,report):
    if data_class not in ("private","local_only","public") or kind not in ("exact","code","research"):raise ValueError("Invalid classification")
    group=next((k for k,v in GROUPS.items() if language in v),None)
    if not group:raise ValueError("Unknown language")
    row=report.get("results",{}).get(group,{})
    result={"group":group,"language":language,"data_class":data_class,"candidate_status":row.get("status","not_observed"),"automatic_external_transfer":False,"automatic_spend":False,"automatic_adapter_loading":False}
    if kind=="exact":result.update(route="deterministic_local",reason="Prefer verified arithmetic and toolchains")
    elif available:result.update(route="local_base_model",reason="No specialist adapter auto-promoted; review candidates separately")
    elif data_class=="public":result.update(route="reviewed_external_handoff",provider_candidates=["openai","claude","gemini"],reason="Explicit approval and public-only synthetic API probe required")
    else:result.update(route="defer_local",reason="Private data stays local")
    return result
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--language",required=True);p.add_argument("--data-class",required=True);p.add_argument("--kind",choices=["exact","code","research"],required=True);a=p.parse_args(argv)
    try:report=json.loads(REPORT.read_text())
    except (OSError,ValueError):report={}
    print(json.dumps(choose(a.language,a.data_class,a.kind,guardian(True)["allowed"] and ready(),report),indent=2))
if __name__=="__main__":main()
