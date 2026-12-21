"""Stage an additive metadata-only patch against the known specialist worker.

Use patch_worker on source text; deploy only with the existing worker lock,
resource policy and a byte-for-byte backup. No training or promotion here.
"""


def patch_worker(source):
    replacements = (
        ("from output_diagnostics import diagnose\n",
         "from output_diagnostics import diagnose\nfrom adapter_lineage import capture_parent, capture_lineage\n"),
        ("    prior=None;known_hashes={generation:fingerprint}",
         "    prior=None;prior_report=None;known_hashes={generation:fingerprint}"),
        ("prior=p.parent/\"adapter\";break", "prior=p.parent/\"adapter\";prior_report=p;break"),
        ("    if prior:m=PeftModel.from_pretrained(m,prior,is_trainable=True)\n",
         "    parent_lineage=capture_parent(prior_report)\n"
         "    if prior:\n"
         "        m=PeftModel.from_pretrained(m,prior,is_trainable=True)\n"
         "        if capture_parent(prior_report)!=parent_lineage:\n"
         "            parent_lineage={\"error\":\"parent_changed_during_load\"}\n"),
        ("    report_write(dest,\"report.json\",report);record(dest,\"concluido\"",
         "    report[\"lineage\"]=capture_lineage(parent_lineage,dest/\"adapter\" if report[\"adapter_saved\"] else None)\n"
         "    report_write(dest,\"report.json\",report);record(dest,\"concluido\""),
    )
    for before, after in replacements:
        if source.count(before) != 1:
            raise ValueError("worker anchor absent or ambiguous")
        source = source.replace(before, after, 1)
    compile(source, "specialist_worker_candidate.py", "exec")
    return source
