#!/usr/bin/env python3
"""Offline operation-claim vs. durable-receipt audit, Python 3.10+."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

def require(obj, fields):
    if not isinstance(obj, dict) or set(obj) != set(fields):
        raise ValueError(f"expected exactly these fields: {', '.join(fields)}")
    return obj

def label(x):
    if not isinstance(x, str) or not x or len(x) > 200 or not x.strip() == x:
        raise ValueError("expected nonempty string identifier")
    return x

def instant(x):
    if not isinstance(x, str):
        raise ValueError("expected ISO timestamp with timezone")
    dt = datetime.fromisoformat(x.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timestamps must have timezone")
    return dt.astimezone(timezone.utc)

def array(x):
    if not isinstance(x, list):
        raise ValueError("expected JSON array")
    return x

def audit(manifest):
    require(manifest, ["version","policies","coverage","claims","receipts"])
    if type(manifest["version"]) is not int or manifest["version"] != 1:
        raise ValueError("unsupported version")
    policies = {}
    for p in array(manifest["policies"]):
        require(p, ["operation","claim_source","requires"])
        op = label(p["operation"])
        cs = label(p["claim_source"])
        rules = {}
        for r in array(p["requires"]):
            require(r, ["kind","source"])
            k, s = label(r["kind"]),label(r["source"])
            if k in rules or s == cs:
                raise ValueError("duplicate receipt kind or claim source used as independent source")
            rules[k] = s
        if op in policies or not rules:
            raise ValueError("duplicate operation or empty receipt requirement")
        policies[op] = (cs,rules)
    coverage = {}
    for c in array(manifest["coverage"]):
        require(c, ["source","tenant","operation","from","through"])
        key = tuple(label(c[k]) for k in ("source","tenant","operation"))
        start,end = instant(c["from"]),instant(c["through"])
        if key in coverage or start > end or key[2] not in policies:
            raise ValueError("invalid or duplicate coverage")
        coverage[key] = (start,end)
    index = {}
    effects = {}
    for r in array(manifest["receipts"]):
        require(r, ["source","tenant","operation","correlation","kind","effect_id","committed_at"])
        s,t,o,c,k,e = (label(r[a]) for a in ("source","tenant","operation","correlation","kind","effect_id"))
        when = instant(r["committed_at"])
        key=(s,t,o,c,k)
        identity=(s,k,e)
        value=(key,when)
        if identity in effects and effects[identity] != value:
            raise ValueError("conflicting receipt identity")
        effects[identity] = value
        index.setdefault((s,o,c,k),{}).setdefault(t,{})[e] = when
    results = []
    claim_ids = set()
    for cl in array(manifest["claims"]):
        require(cl, ["id","source","tenant","operation","correlation","started_at","claimed_at"])
        i,s,t,o,c = (label(cl[a]) for a in ("id","source","tenant","operation","correlation"))
        start,claim = instant(cl["started_at"]),instant(cl["claimed_at"])
        if i in claim_ids or start > claim or o not in policies or s != policies[o][0]:
            raise ValueError("invalid or duplicate claim, operation, or source")
        claim_ids.add(i)
        checks = []
        for kind, source in sorted(policies[o][1].items()):
            tenants = index.get((source,o,c,kind),{})
            matching = tenants.get(t,{})
            current = {e:w for e,w in matching.items() if start <= w <= claim}
            later = {e:w for e,w in matching.items() if w > claim}
            earlier = {e:w for e,w in matching.items() if w < start}
            cross = sorted(x for x,events in tenants.items() if x != t and any(start <= w for w in events.values()))
            window = coverage.get((source,t,o))
            complete = bool(window and window[0] <= start and window[1] >= claim)
            findings = []
            if len(current)+len(later) > 1:
                findings.append("MULTIPLE_EFFECT_IDS")
            if cross:
                findings.append("CROSS_TENANT_CORRELATION")
            if earlier:
                findings.append("PRE_OPERATION_RECEIPT")
            if not current:
                if not complete:
                    findings.append("INSUFFICIENT_COVERAGE")
                elif later:
                    findings.append("PREMATURE_SUCCESS")
                else:
                    findings.append("MISSING_RECEIPT")
            elif not complete:
                findings.append("INSUFFICIENT_COVERAGE")
            checks.append({"kind":kind,"source":source,"findings":findings or ["SUPPORTED"],
                           "coverage_asserted_through_claim":complete,
                           "on_time_effect_ids":sorted(current),
                           "late_effect_ids":sorted(later),
                           "pre_operation_effect_ids":sorted(earlier),
                           "correlation_in_other_tenants":cross})
        results.append({"id":i,"tenant":t,"operation":o,"correlation":c,"checks":checks})
    fail_codes={"MISSING_RECEIPT","PREMATURE_SUCCESS","MULTIPLE_EFFECT_IDS"}
    codes={code for r in results for ch in r["checks"] for code in ch["findings"]}
    verdict="FAIL" if codes & fail_codes else "REVIEW" if codes - {"SUPPORTED"} or not results else "SUPPORTED"
    return {"version":1,"verdict":verdict,"claims":results}

def strict_object(pairs):
    out={}
    for k,v in pairs:
        if k in out:
            raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args=parser.parse_args()
    try:
        if args.manifest.stat().st_size > 16*1024*1024:
            raise ValueError("manifest exceeds 16 MiB")
        report=audit(json.loads(args.manifest.read_text(encoding="utf8"),object_pairs_hook=strict_object))
    except (ValueError,OSError,OverflowError,RecursionError) as exc:
        print(json.dumps({"error":str(exc)}),file=sys.stderr)
        return 2
    print(json.dumps(report,sort_keys=True,indent=2))
    return {"SUPPORTED":0,"FAIL":1,"REVIEW":3}[report["verdict"]]

if __name__ == "__main__":
    sys.exit(main())
