"""Final descriptive analysis of the frozen 144-slot factorial.
All attempts count; unresolved execution remains separate from confirmed failure.
No new inference, grading, repair, or official benchmark claims.
"""
import argparse,json
from collections import Counter
from pathlib import Path
from src.runner.one_shot_text_transport import digest,need

ROOT=Path(__file__).resolve().parents[1]
COLLECTION=ROOT/"reports/g3_reference_transport_actual_collection_20261201.json"
EVALUATION=ROOT/"reports/g3_reference_transport_actual_evaluation_20261201.json"
REPORT=ROOT/"reports/g3_reference_transport_actual_paired_analysis_20261201.json"
CSHA="c9c02a06ab870c6108e63ffa719accdd3e7500c4cf2038511181db2a60a205b3"
ESHA="67b10f5042e938738eb0b0db13b72a4dd52d3f492db0d73be6e894fa394b85e5"
MANIFEST="ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f"
ARMS=("D_FULL","D_MANAGED","I_NATIVE")
REFS=("legacy","current")
TRANS=("line","exact")
METRICS=("input_tokens","output_tokens","total_tokens","reasoning_tokens")

def load():
    cb,eb=COLLECTION.read_bytes(),EVALUATION.read_bytes()
    need(digest(cb)==CSHA and digest(eb)==ESHA,"Frozen evidence drift")
    return json.loads(cb),json.loads(eb)

def analyze(c,e):
    tasks=[f"OWN-REF-TRANS-{i:03}" for i in range(1,13)]
    cells=[r+"/"+t+"/"+a for r in REFS for t in TRANS for a in ARMS]
    expected={t+"/"+cell for t in tasks for cell in cells}
    need(c["manifest_sha256"]==e["manifest_sha256"]==MANIFEST and e["collection_sha256"]==CSHA and
         set(c["order"])==set(c["slots"])==set(e["results"])==expected and len(c["order"])==144,
         "Cohort drift")
    need(c["real_generation_requests"]==c["real_count_requests"]==144 and c["retries"]==0 and
         c["remaining_reserved_micro_usd"]==0 and e["slots"]==144 and
         e["additional_provider_calls"]==0 and not e["candidate_repair"],"Run scope drift")
    for s in c["order"]:
        rr=c["slots"][s];v=e["results"][s];x=v["claim"];g=v["result"]
        need(x["slot"]==s and x["collection_sha256"]==CSHA and
             x["source_sha256"]==rr["source_sha256"] and x["response_sha256"]==rr["generation_body_sha256"] and
             x["final_sha256"]==rr["receipt"].get("final_sha256") and v["usage"]==rr["receipt"]["usage"],
             "Receipt mismatch")
        need((g["itt_success"] is True and g["status"]=="PASS" and g["grade"]["status"]=="OWN_CRUD_NATIVE_PASS" and g["host_grade_equal"]) or
             (g["itt_success"] is False and g["status"] in ("SUBMISSION_REJECTED","XML_COMPILER_REJECTED","NATIVE_GRADE_REJECTED")) or
             (g["itt_success"] is None and g["status"].startswith("UNRESOLVED")),"Outcome mismatch")
    def aggregate(slots):
        rr=[e["results"][s] for s in slots]
        p=sum(x["result"]["itt_success"] is True for x in rr)
        f=sum(x["result"]["itt_success"] is False for x in rr)
        u=sum(x["result"]["itt_success"] is None for x in rr)
        return {"slots":len(rr),"passed":p,"failed":f,"unresolved":u,
                "confirmed_success_rate":p/len(rr),"upper_if_all_unresolved_pass":(p+u)/len(rr),
                **{k:sum(x["usage"][k] for x in rr) for k in METRICS}}
    by_condition={cell:aggregate([task+"/"+cell for task in tasks]) for cell in cells}
    by_arm={a:aggregate([task+"/"+cell for task in tasks for cell in cells if cell.endswith("/"+a)]) for a in ARMS}
    def compare(left,right):
        rows=[];cats=Counter()
        for task in tasks:
            l=e["results"][task+"/"+left];r=e["results"][task+"/"+right]
            x,y=l["result"]["itt_success"],r["result"]["itt_success"]
            cat=("unresolved" if x is None or y is None else "both_pass" if x and y else "left_only" if x else "right_only" if y else "neither")
            cats[cat]+=1
            rows.append({"task_id":task,"left_success":x,"right_success":y,"pair":cat,
                         "right_minus_left_tokens":{k:r["usage"][k]-l["usage"][k] for k in METRICS}})
        # Bounds retain all scheduled task pairs, even if an execution failed to resolve.
        lows=[];highs=[]
        for row in rows:
            x,y=row["left_success"],row["right_success"]
            lows.append(int(y is True)-int(x is not False))
            highs.append(int(y is not False)-int(x is True))
        both=[row for row in rows if row["pair"]=="both_pass"]
        return {"left":left,"right":right,"pairs":len(rows),
                "categories":{k:cats[k] for k in ("both_pass","left_only","right_only","neither","unresolved")},
                "net_success_difference_bounds_right_minus_left":[sum(lows),sum(highs)],
                "all_attempt_token_difference":{k:sum(r["right_minus_left_tokens"][k] for r in rows) for k in METRICS},
                "both_pass_secondary":{"n":len(both),"token_difference":{k:sum(r["right_minus_left_tokens"][k] for r in both) for k in METRICS} if both else None},
                "task_rows":rows}
    comparisons={
        "reference":[compare("legacy/"+t+"/"+a,"current/"+t+"/"+a) for t in TRANS for a in ARMS],
        "transport":[compare(r+"/line/"+a,r+"/exact/"+a) for r in REFS for a in ARMS],
        "representation":[compare(r+"/"+t+"/"+a,r+"/"+t+"/"+b) for r in REFS for t in TRANS for i,a in enumerate(ARMS) for b in ARMS[i+1:]]}
    interaction={}
    for a in ARMS:
        rr=[]
        for task in tasks:
            v=[e["results"][task+"/"+cell+"/"+a]["result"]["itt_success"] for cell in ("legacy/line","legacy/exact","current/line","current/exact")]
            d=(int(v[3])-int(v[2])-int(v[1])+int(v[0])) if all(x is not None for x in v) else None
            rr.append({"task_id":task,"difference_in_differences":d})
        values=[r["difference_in_differences"] for r in rr if r["difference_in_differences"] is not None]
        interaction[a]={"resolved_tasks":len(values),"unresolved_tasks":12-len(values),"resolved_mean":sum(values)/len(values) if values else None,"task_rows":rr}
    total=aggregate(c["order"])
    need((total["passed"],total["failed"],total["unresolved"])==(113,28,3)==(e["passed"],e["failed"],e["unresolved"]),"Settlement mismatch")
    return {"status":"FINAL_DESCRIPTIVE_PAIRED_ANALYSIS","collection_sha256":CSHA,"evaluation_sha256":ESHA,
            "manifest_sha256":MANIFEST,"analysis_unit":"12 paired synthetic wall creation tasks",
            "total":total,"by_arm":by_arm,"by_condition":by_condition,"paired_comparisons":comparisons,
            "reference_transport_interaction":interaction,
            "statuses":dict(Counter(x["result"]["status"] for x in e["results"].values())),
            "cost":{"rounded_accounted_micro_usd":c["rounded_budget_accounted_micro_usd"],"generation_cost_estimate_usd":c["generation_cost_estimate_usd"],"count_request_contingency_usd":c["count_request_contingency_usd"],"invoice_reconciled":False},
            "limitations":["developmental wall creation only","twelve paired tasks, not 144 independent samples","reference bundles differ in content and length","host XML vs isolated Python runtime","three unresolved Python executions","surrogate native evaluator, not official external benchmark"],
            "additional_provider_calls":0,"official_tasks_scored":0}

def main():
    p=argparse.ArgumentParser();p.add_argument("--write",action="store_true");p.add_argument("--check",action="store_true")
    a=p.parse_args();r=analyze(*load());raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
    if a.write:
        with REPORT.open("xb") as f:f.write(raw)
    if a.check:need(REPORT.read_bytes()==raw,"Analysis drift")
    print("ANALYSIS_SHA256",digest(raw))
    print(json.dumps({"total":r["total"],"by_arm":r["by_arm"],"cost":r["cost"]},sort_keys=True))
if __name__=="__main__":main()
