"""Descriptive task-paired analysis of the frozen actual 36-slot cohort.

No new provider calls or evaluation. All attempts retained. Six paired tasks
per arm; no confirmatory significance or population-generalization claim.
"""
from collections import Counter
from pathlib import Path
import argparse,json
from tools import evaluate_creation_guidance_actual as ev
from src.runner.one_shot_text_transport import need,digest

COLLECTION_SHA="d36efc2a0d3781d61177ba4334d131191ded3b3f33ff87aff7bb9aa367405edf"
EVALUATION_SHA="8821570bb99a858e32d15bf3f0b60c7a2d6a724477fabfe2e6e017ab2c4e6db9"
ANALYSIS=ev.w.ROOT/"reports/g3_creation_guidance_actual_paired_analysis_20261201.json"
ARMS=("D_FULL","D_MANAGED","I_NATIVE")
VARIANTS=("baseline","clarified")
METRICS=("input_tokens","output_tokens","total_tokens","reasoning_tokens")

def load():
    c=ev.COLLECTION.read_bytes();e=ev.EVALUATION.read_bytes()
    need(digest(c)==COLLECTION_SHA and digest(e)==EVALUATION_SHA,"Actual report drift")
    return json.loads(c),json.loads(e)

def analyze(c,e):
    tasks=[x["id"] for x in ev.controls.a.cases()]
    order=[task+"/"+v+"/"+a for task,row in zip(tasks,ev.controls.a.orders(),strict=True)
           for v,a in (cell.split("/") for cell in row)]
    need(c["manifest_sha256"]==e["manifest_sha256"]==ev.w.PIN and
         e["collection_sha256"]==COLLECTION_SHA and c["approval_sha256"]==ev.APPROVAL_SHA and
         c["model"]==e["model"]==ev.w.p.MODEL and c["order"]==order and
         set(c["slots"])==set(e["results"])==set(order),"Cohort mismatch")
    need(c["real_generation_requests"]==c["real_count_requests"]==36 and c["retries"]==0
         and c["remaining_reserved_micro_usd"]==0 and e["slots"]==36 and
         e["additional_provider_calls"]==0 and not e["candidate_repair"],"Wrong experiment scope")
    for slot in order:
        r=c["slots"][slot];v=e["results"][slot];claim=v["claim"];out=v["result"]
        need(claim["slot"]==slot and claim["collection_sha256"]==COLLECTION_SHA and
             claim["source_sha256"]==r["source_sha256"] and claim["response_sha256"]==r["generation_body_sha256"]
             and claim["final_sha256"]==r["receipt"].get("final_sha256") and
             v["usage"]==r["receipt"]["usage"],"Evaluation receipt mismatch")
        need(out["itt_success"] is True and out["status"]=="PASS" and
             out["grade"]["status"]=="OWN_CRUD_NATIVE_PASS" and out["host_grade_equal"]
             or out["itt_success"] is False and out["status"]!="PASS"
             or out["itt_success"] is None and out["status"].startswith("UNRESOLVED"),"Inconsistent outcome")

    def aggregate(slots):
        rr=[e["results"][s] for s in slots]
        return {"slots":len(rr),"passed":sum(r["result"]["itt_success"] is True for r in rr),
                "failed":sum(r["result"]["itt_success"] is False for r in rr),
                "unresolved":sum(r["result"]["itt_success"] is None for r in rr),
                **{k:sum(r["usage"][k] for r in rr) for k in METRICS}}

    condition={v+"/"+a:aggregate([t+"/"+v+"/"+a for t in tasks])
               for v in VARIANTS for a in ARMS}
    by_arm={a:aggregate([t+"/"+v+"/"+a for t in tasks for v in VARIANTS]) for a in ARMS}

    def compare(left,right):
        rows=[];categories=Counter()
        for t in tasks:
            l=e["results"][t+"/"+left];r=e["results"][t+"/"+right]
            x,y=l["result"]["itt_success"],r["result"]["itt_success"]
            label=("unresolved" if x is None or y is None else
                   "both_pass" if x and y else "left_only" if x else "right_only" if y else "neither_pass")
            categories[label]+=1
            rows.append({"task_id":t,"left_success":x,"right_success":y,"pair":label,
                         "right_minus_left_tokens":{k:r["usage"][k]-l["usage"][k] for k in METRICS}})
        matched=[r for r in rows if r["pair"]=="both_pass"]
        return {"left":left,"right":right,"pairs":len(rows),
                "categories":{k:categories[k] for k in ("both_pass","left_only","right_only","neither_pass","unresolved")},
                "net_success_difference_right_minus_left":categories["right_only"]-categories["left_only"] if not categories["unresolved"] else None,
                "all_attempt_token_difference":{k:sum(r["right_minus_left_tokens"][k] for r in rows) for k in METRICS},
                "paired_success_only":{"n":len(matched),"excluded":len(rows)-len(matched),
                    "token_difference":{k:sum(r["right_minus_left_tokens"][k] for r in matched) for k in METRICS} if matched else None},
                "task_rows":rows}

    guidance={a:compare("baseline/"+a,"clarified/"+a) for a in ARMS}
    representation={v:{a+"__vs__"+b:compare(v+"/"+a,v+"/"+b)
          for j,a in enumerate(ARMS) for b in ARMS[j+1:]} for v in VARIANTS}
    errors=Counter((r["rejection_diagnostic"]["stage"],r["rejection_diagnostic"]["reason"])
        for r in c["slots"].values() if r["rejection_diagnostic"])
    total=aggregate(order)
    need(total["passed"]==e["passed"] and total["failed"]==e["failed"] and total["unresolved"]==e["unresolved"],"Summary mismatch")
    return {"status":"DESCRIPTIVE_PAIRED_ANALYSIS","collection_sha256":COLLECTION_SHA,
            "evaluation_sha256":EVALUATION_SHA,"manifest_sha256":ev.w.PIN,
            "analysis_unit":"six paired synthetic wall creation tasks per condition",
            "total":total,"by_condition":condition,"by_arm":by_arm,
            "guidance_comparison":guidance,"representation_comparison":representation,
            "submission_rejections":[{"stage":s,"reason":r,"n":n} for (s,r),n in sorted(errors.items())],
            "cost":{"generation_estimate_usd":c["generation_cost_estimate_usd"],
                "count_contingency_usd":c["count_request_contingency_usd"],
                "rounded_accounted_micro_usd":c["rounded_budget_accounted_micro_usd"],"invoice_reconciled":False},
            "limitations":["developmental synthetic wall creation only","six paired tasks, not 36 independent tasks",
                "guidance changes content and length","provider drift not fully controlled","XML host compilation versus Docker Python execution",
                "source-relative surrogate grader, not official benchmark","one attempt, no repair or feedback"],
            "additional_provider_calls":0,"official_tasks_scored":0}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--write-report",action="store_true")
    args=ap.parse_args();r=analyze(*load())
    if args.write_report:print("ANALYSIS_SHA256",ev.write(ANALYSIS,r),flush=True)
    print(json.dumps({"total":r["total"],"by_arm":r["by_arm"],
        "guidance":{a:{"categories":g["categories"],"all_attempt_token_difference":g["all_attempt_token_difference"]} for a,g in r["guidance_comparison"].items()}},sort_keys=True))
    return 0
if __name__=="__main__":raise SystemExit(main())
