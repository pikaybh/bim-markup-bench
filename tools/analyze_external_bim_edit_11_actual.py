"""Combine the frozen first 9 and remaining 24, never re-execute or re-score."""
import argparse,json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from tools import external_bim_edit_remaining24 as w
from tools import evaluate_external_bim_edit_remaining24 as e
from src.runner.one_shot_text_transport import need,digest
REPORT=e.ROOT/"reports/external_bim_edit_11_task_actual_20261201.json"
ARMS=("D_MANAGED","I_NATIVE","D_FULL")
METRICS=("input_tokens","output_tokens","total_tokens","reasoning_tokens")

def analyze():
    w.prior_pins()
    firstc=json.loads(w.prior.COLLECTION.read_bytes());firste=json.loads(w.prior.EVALUATION.read_bytes())
    lastc=json.loads(e.COLLECTION.read_bytes());laste=json.loads(e.EVALUATION.read_bytes())
    plan=json.loads(w.prior.CONTINUATION.read_bytes())
    expected_first={r["slot"]:r["request_sha256"] for r in plan["completed_slots"]}
    expected_last={r["slot"]:r["request_sha256"] for r in plan["remaining_slots"]}
    need(len(expected_first)==9 and len(expected_last)==24 and not set(expected_first)&set(expected_last),"Disjoint roster required")
    for c,r,expected,cp in ((firstc,firste,expected_first,w.prior.COLLECTION),(lastc,laste,expected_last,e.COLLECTION)):
        need(r["collection_sha256"]==digest(cp.read_bytes()) and set(c["slots"])==set(r["results"])==set(expected)
             and c["actual_generation_calls"]==c["actual_count_calls"]==len(expected)
             and c["retries"]==r["retries"]==r["additional_provider_calls"]==0 and not r["candidate_repair"],"Cohort or scope drift")
        for slot,req in expected.items():
            x=c["slots"][slot];y=r["results"][slot]
            need(x["request_sha256"]==req and y["claim"]["slot"]==slot and
              y["claim"]["collection_sha256"]==r["collection_sha256"] and y["claim"]["source_sha256"]==x["source_sha256"]
              and y["claim"]["response_body_sha256"]==x["response_body_sha256"] and
              y["claim"]["final_sha256"]==x["receipt"].get("final_sha256") and y["usage"]==x["receipt"]["usage"],
              "Receipt or evaluation claim mismatch")
    slots=firstc["slots"]|lastc["slots"];results=firste["results"]|laste["results"]
    need(len({x["receipt"]["response_id_sha256"] for x in slots.values()})==33,"Repeated response ID")
    screened=json.loads(w.c.screen.REPORT.read_bytes())
    tasks=[r for r in screened["rows"] if r["status"]=="LOCAL_REQUEST_READY_RIGHTS_AND_APPROVAL_PENDING"]
    need(len(tasks)==11 and set(results)=={t["task_id"]+"/"+a for t in tasks for a in ARMS},"Original frozen task roster mismatch")
    def aggregate(ids):
        rr=[results[s] for s in ids];n=len(rr)
        outcomes=[x["result"] for x in rr]
        p=sum(x["strict_itt"] is True for x in outcomes);f=sum(x["strict_itt"] is False for x in outcomes)
        u=n-p-f;measured=[x["itt_score"] for x in outcomes if x["itt_score"] is not None]
        need(all(isinstance(x,(int,float)) and 0<=x<=1 for x in measured),"Score outside bounds")
        unknown=n-len(measured)
        return {"slots":n,"strict_pass":p,"strict_fail":f,"strict_unresolved":u,
                "strict_success_lower":p/n,"strict_success_upper":(p+u)/n,
                "mean_itt_score_lower":sum(measured)/n,"mean_itt_score_upper":(sum(measured)+unknown)/n,
                "unknown_composite_scores":unknown,"native_ifc_outputs":sum(x["compiled"] for x in outcomes),
                "statuses":dict(Counter(x["status"] for x in outcomes)),
                **{k:sum(x["usage"][k] for x in rr) for k in METRICS}}
    by_arm={a:aggregate([t["task_id"]+"/"+a for t in tasks]) for a in ARMS}
    by_op={op:{a:aggregate([t["task_id"]+"/"+a for t in tasks if t["operation"]==op]) for a in ARMS} for op in ("create","update","delete")}
    paired={}
    for a,b in (("D_MANAGED","I_NATIVE"),("D_MANAGED","D_FULL"),("D_FULL","I_NATIVE")):
        cats=Counter();ds=[]
        for t in tasks:
            tid=t["task_id"];x=results[tid+"/"+a]["result"];y=results[tid+"/"+b]["result"];u=x["strict_itt"];v=y["strict_itt"]
            cats["unresolved" if u is None or v is None else "both_pass" if u and v else "left_only" if u else "right_only" if v else "neither"]+=1
            ds.append({"task_id":tid,"left_strict":u,"right_strict":v,"left_score":x["itt_score"],"right_score":y["itt_score"],
                "left_minus_right_output_tokens":results[tid+"/"+a]["usage"]["output_tokens"]-results[tid+"/"+b]["usage"]["output_tokens"]})
        paired[a+"_vs_"+b]={"pairs":11,"strict_categories":dict(cats),"rows":ds}
    totalcost=firstc["cost"]["rounded_accounted_micro_usd"]+lastc["cost"]["rounded_accounted_micro_usd"]
    need(lastc["cost"]["rounded_accounted_micro_usd"]<=w.CAP and totalcost<=w.c.CAP,"Budget overrun")
    return {"status":"ACTUAL_EXTERNAL_11_TASK_33_SLOT_MATCHED_COHORT","prior_collection_sha256":w.COLLECTION_PIN,
        "prior_evaluation_sha256":w.EVALUATION_PIN,"remaining_collection_sha256":digest(e.COLLECTION.read_bytes()),
        "remaining_evaluation_sha256":digest(e.EVALUATION.read_bytes()),"screen_sha256":w.c.SCREEN_SHA,
        "tasks":11,"exact_source_hashes":len({t["source_sha256"] for t in tasks}),"actual_generation_calls":33,"reused_completed_slots":9,
        "new_generation_calls":24,"retries":0,"total":aggregate(list(results)),"by_arm":by_arm,"by_operation":by_op,
        "paired_comparisons":paired,"scope_screen_counts":screened["counts"],"separate_prior_smoke_not_pooled":True,
        "cost":{"accounted_micro_usd":totalcost,"remaining24_accounted_micro_usd":lastc["cost"]["rounded_accounted_micro_usd"],
            "generation_estimate_usd":str(sum(Decimal(x["cost"]["generation_estimate_usd"]) for x in (firstc,lastc))),
            "count_contingency_usd":str(sum(Decimal(x["cost"]["count_contingency_usd"]) for x in (firstc,lastc))),
            "invoice_reconciled":False},"official_equivalence":False,
        "limitations":["capacity-selected 11 of original 36, not representative or blind-certified","9 exact source hashes, not independently certified source families","masked common observations","independent IFC scorer not author executable","rejected submissions scored zero ITT; unresolved kept as bounds","descriptive paired pilot, no confirmatory statistical claim"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("--write",action="store_true");p.add_argument("--check",action="store_true")
    a=p.parse_args();r=analyze();raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
    if a.write:
        with REPORT.open("xb") as h:h.write(raw)
    if a.check:need(REPORT.read_bytes()==raw,"Aggregate report drift")
    print("REPORT_SHA256",digest(raw),flush=True)
    print(json.dumps({k:r[k] for k in ("total","by_arm","by_operation","cost")},sort_keys=True),flush=True)
if __name__=="__main__":main()
