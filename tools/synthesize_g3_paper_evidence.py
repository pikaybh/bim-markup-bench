"""Descriptive synthesis of frozen results; no new trials, no pooling estimands."""
import argparse,hashlib,json,math
from pathlib import Path
from collections import Counter
from decimal import Decimal
ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"reports/g3_paper_evidence_synthesis_20261202.json"
PINS={
"own":"reports/g3_reference_transport_actual_paired_analysis_20261201.json",
"v1":"reports/external_bim_edit_11_task_actual_20261201.json",
"v2":"reports/external_bim_edit_v2_actual_comparison.json",
"gate":"reports/external_bim_edit_unseen_source_screen_v1_20261202.json",
}
SHA={
"own":"786b1fa0de2b081a18fe6f1700ffabd4307c5d08b94be07c418a77d9b48f5e6a",
"v1":"e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9",
"v2":"9f8a961e5f92e7ed089c680ee58e010b2aa16b040bba5830d6266e1dd0342976",
"gate":"4aee14078fac3b1a528f7b489f7f0e34a587ad7c345c7245f9c2c2c11613f36e",
}
ARMS=("D_MANAGED","I_NATIVE","D_FULL")
def need(x,msg):
    if not x:raise ValueError(msg)
def digest(b):return hashlib.sha256(b).hexdigest()
def inputs():
    r={}
    for k,p in PINS.items():
        raw=(ROOT/p).read_bytes();need(digest(raw)==SHA[k],"Frozen evidence drift: "+k)
        r[k]=json.loads(raw)
    return r
def arm(x,own=False):
    n=x["slots"];p=x["passed" if own else "strict_pass"];f=x["failed" if own else "strict_fail"];u=x["unresolved" if own else "strict_unresolved"]
    need(p+f+u==n and n>0,"Bad denominator")
    i,o,t=x["input_tokens"],x["output_tokens"],x["total_tokens"]
    need(i+o==t and 0<=x["reasoning_tokens"]<=o,"Bad token accounting")
    return {"attempts":n,"pass":p,"fail":f,"unresolved":u,"strict_rate_bounds":[p/n,(p+u)/n],
        "mean_itt_bounds":None if own else [x["mean_itt_score_lower"],x["mean_itt_score_upper"]],
        "input_tokens":i,"output_tokens":o,"reasoning_tokens":x["reasoning_tokens"],"total_tokens":t,
        "input_fraction":i/t,"output_tokens_per_attempt":o/n,"total_tokens_per_attempt":t/n,
        "native_ifc_outputs":x.get("native_ifc_outputs"),"statuses":x.get("statuses")}
def contrast(m,n):
    return {"strict_difference_bounds_managed_minus_python":[m["strict_rate_bounds"][0]-n["strict_rate_bounds"][1],m["strict_rate_bounds"][1]-n["strict_rate_bounds"][0]],
        "mean_difference_bounds_managed_minus_python":None if m["mean_itt_bounds"] is None else
        [m["mean_itt_bounds"][0]-n["mean_itt_bounds"][1],m["mean_itt_bounds"][1]-n["mean_itt_bounds"][0]],
        "output_reduction_fraction":1-m["output_tokens"]/n["output_tokens"],
        "total_reduction_fraction":1-m["total_tokens"]/n["total_tokens"]}
def build():
    z=inputs();own,v1,v2,g=(z[k] for k in ("own","v1","v2","gate"))
    need(v2["heldout"] is False and v1["official_equivalence"] is False and g["launch_allowed"] is False,"Scope drift")
    studies={}
    for k,x in (("own",own),("v1",v1),("v2",v2)):
        a={a:arm(x["by_arm"][a]["v2"] if k=="v2" else x["by_arm"][a],k=="own") for a in ARMS}
        need({r["attempts"] for r in a.values()}=={48 if k=="own" else 11},"Roster drift")
        studies[k]={"by_arm":a,"managed_vs_python":contrast(a["D_MANAGED"],a["I_NATIVE"]),
            "attempts":sum(r["attempts"] for r in a.values()),"task_units":12 if k=="own" else 11,
            "independent_family_count_verified":False,"heldout":False}
    # Aggregate the four repeated own contrasts as descriptive pair counts;
    # not 48 independent trials and no inferential p-value.
    p=[r for r in own["paired_comparisons"]["representation"] if r["left"].endswith("/D_MANAGED") and r["right"].endswith("/I_NATIVE")]
    need(len(p)==4 and all(r["pairs"]==12 for r in p),"Own paired roster drift")
    counts=Counter()
    tasks={}
    for r in p:
        counts.update(r["categories"])
        for t in r["task_rows"]:
            row=tasks.setdefault(t["task_id"],[])
            row.append((t["left_success"],t["right_success"]))
    need(len(tasks)==12 and all(len(x)==4 for x in tasks.values()),"Own task cluster drift")
    groups=[]
    for tid,rr in sorted(tasks.items()):
        lo=sum(int(a is True)-int(b is not False) for a,b in rr)
        hi=sum(int(a is not False)-int(b is True) for a,b in rr)
        groups.append({"task_id":tid,"managed_minus_python_pass_count_bounds":[lo,hi],"conditions":4})
    studies["own"]["pair_counts_managed_vs_python"]=dict(counts)
    studies["own"]["per_task_four_condition_difference_bounds"]=groups
    studies["own"]["by_condition"]={k:arm(v,True) for k,v in own["by_condition"].items()}
    studies["v1"]["pair_counts_managed_vs_python"]=v1["paired_comparisons"]["D_MANAGED_vs_I_NATIVE"]["strict_categories"]
    studies["v2"]["pair_counts_managed_vs_python"]=v2["paired_strict_comparisons"]["D_MANAGED_vs_I_NATIVE"]
    operations={}
    for s,r in v2["results"].items():
        tid,a=s.split("/");op={"CRE":"create","DEL":"delete","UPD":"update"}[tid.split("-")[1]]
        operations.setdefault(op,{}).setdefault(a,[]).append(r)
    studies["v2"]["by_operation"]={op:{a:{"attempts":len(rr),"pass":sum(r["strict_itt"] is True for r in rr),
        "unresolved":sum(r["strict_itt"] is None for r in rr),"mean_itt":sum(r["itt_score"] for r in rr)/len(rr)}
        for a,rr in arms.items()} for op,arms in operations.items()}
    v2diff=[]
    for tid in sorted({s.split("/")[0] for s in v2["results"]}):
        m=v2["results"][tid+"/D_MANAGED"];n=v2["results"][tid+"/I_NATIVE"]
        v2diff.append({"task_id":tid,"managed_minus_python_score":m["itt_score"]-n["itt_score"]})
    studies["v2"]["score_pair_direction"]=dict(Counter("managed_higher" if r["managed_minus_python_score"]>0 else "python_higher" if r["managed_minus_python_score"]<0 else "tie" for r in v2diff))
    studies["v2"]["score_pair_rows"]=v2diff
    studies["v2"]["v1_to_v2_strict_transitions"]={a:v2["by_arm"][a]["strict_transitions"] for a in ARMS}
    # Accounting only: not a pooled efficacy estimate or a sample size for inference.
    allrows=[r for s in studies.values() for r in s["by_arm"].values()]
    total={k:sum(r[k] for r in allrows) for k in ("attempts","pass","fail","unresolved","input_tokens","output_tokens","total_tokens")}
    need(total["attempts"]==210 and total["pass"]+total["fail"]+total["unresolved"]==210,"Main attempt inventory drift")
    total["accounted_estimate_usd"]=str(Decimal(own["cost"]["rounded_accounted_micro_usd"]+v1["cost"]["accounted_micro_usd"]+v2["cost"]["rounded_accounted_micro_usd"])/Decimal(10**6))
    total["invoice_reconciled"]=False
    return {"status":"MAIN_EXPERIMENTS_CLOSED_DESCRIPTIVE_EVIDENCE_ONLY","pins":{k:{"path":PINS[k],"sha256":SHA[k]} for k in PINS},
        "studies":studies,"accounting_only_not_pooled_effect":total,
        "external_v1_v2_same_tasks":True,"external_distinct_source_hashes":9,
        "external_new_candidate_gate":{"tasks":g["task_count"],"planned_slots":g["planned_slots"],"ready_slots":g["ready_slots"],
          "launch_allowed":False,"executed_slots":0,"reason":"lineage unverified; source GUID overlap; one input cap failure"},
        "provider_calls_added":0,"new_candidate_execution":False,"historical_scores_changed":False,
        "claims":{"output_token_advantage_in_all_three_studies":all(s["managed_vs_python"]["output_reduction_fraction"]>0 for s in studies.values()),
          "broad_accuracy_superiority_supported":False,"external_generalization_validated":False,"official_score_equivalence":False},
        "limitations":["internal 12 synthetic straight-wall creation tasks repeated under four reference/transport conditions",
          "external 11 capacity-selected tasks, nine byte-distinct sources, V2 post-hoc same-task retest",
          "shared observation does not imply equivalent expressive power, runtime, schema acceptance or tool policies",
          "ITT failure zeros vs unresolved bounds retained; independent external scorer not official executable",
          "output tokens include reasoning; input dominates external total; estimates not invoices",
          "no pooled effect, no confirmatory inference, no independent-source holdout"]}
def main():
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");a=p.parse_args()
    q=build();raw=(json.dumps(q,sort_keys=True,indent=2)+"\n").encode()
    if a.check:need(REPORT.read_bytes()==raw,"Synthesis replay drift")
    else:
        with REPORT.open("xb") as h:h.write(raw)
    print("SYNTHESIS_SHA",digest(raw),flush=True)
    print("ACCOUNTING",json.dumps(q["accounting_only_not_pooled_effect"]),flush=True)
    for k,s in q["studies"].items():
        print(k,json.dumps(s["managed_vs_python"]),s["pair_counts_managed_vs_python"],flush=True)
    print("V2_SCORE_DIRECTION",q["studies"]["v2"]["score_pair_direction"],flush=True)
    print("V2_OPERATION",json.dumps(q["studies"]["v2"]["by_operation"]),flush=True)
if __name__=="__main__":main()
