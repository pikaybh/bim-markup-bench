"""V2 sealed native evaluation and paired development-retest summary.

Operator authorized one isolated execution per reviewed V2 script; no new
provider calls, repair, historical replay, or modified evaluator.
"""
import argparse,json,math,re
from collections import Counter
from pathlib import Path
from tools import evaluate_external_bim_edit_v2 as e
from src.runner.external_worker_diagnostics import POLICY
from src.runner.generated_candidate import MAX_RESULT_BYTES
from src.imperative_control.tool_policy import preflight_generated_python
from src.runner.one_shot_text_transport import digest,need
from src.data.bim_edit import read_tasks,repo_asset_path
from src.evaluation.bim_edit_scorer import GraderTask

w=e.w
COLLECTION_SHA="f99f2547379400282b5705f47e095f475df83b803c70953b3424957fce2a24aa"
XML_SHA="84c796e7b1b271be58c5308e2ec6730e63f5752c1ac8ed04456ced654a6fdc86"
NATIVE_REPORT=e.ROOT/"reports/external_bim_edit_v2_actual_native_evaluation.json"
SUMMARY=e.ROOT/"reports/external_bim_edit_v2_actual_comparison.json"
REVIEWED={
"WIN-CRE-DIR-A-001/I_NATIVE":"3dd9867214ffc507dce6d19ce98d062b8689dc79eadccd9800fd5881313a2eec",
"SLB-CRE-SPA-A-001/I_NATIVE":"e1d95b78667977fb0da6c50b5f55139a72c080446f92c9bb5d5f502ebc8127c2",
"DOR-CRE-TOP-A-002/I_NATIVE":"059b21314f3bcb4cd063fb3e3211878659260d329d52cb0efb4e0d93e85eb1da",
"ROM-CRE-TOP-A-002/I_NATIVE":"f5f958bb399ae2a1fc50a5427a13842f874688564ed6b9c817faccd12b15f8ae",
"DOR-DEL-DIR-A-001/I_NATIVE":"52b05fba8ec586c4eb6180b17d16159fdc8e3d94b4f9bddedbd3ee5f8bdd02e6",
"ROM-DEL-DIR-A-001/I_NATIVE":"095fb7f1256520632c56e3ed92c3431dac8a87fafa41a719da82170e4eece2bc",
"COL-DEL-SPA-A-001/I_NATIVE":"7021bd974693f420db13562f883bd49dfac9b89118a6d9e0c3f2768ca382278d",
"WIN-UPD-DIR-A-002/I_NATIVE":"30330270d6f327dc502cdf57d77fe5078cc81ee1321fde4f54f887742e5019c4",
"ROM-UPD-DIR-A-001/I_NATIVE":"afc4d21923f3374e50bfc73807fc115b30dac03f6b89010f2711c006bf9146ad",
"ROM-UPD-SPA-A-001/I_NATIVE":"f0c870adcd7e53f96b1ad586aac00a63e74059ef10a96a4efaf1f14d2a169288",
"ROM-UPD-TOP-A-003/I_NATIVE":"f9feb416de502c1a2a4f0f0c05b4c55e4302339fc6d3d9d458f905c75842a906",
}
def pinned(path,sha):
    need(path.is_file() and w.live._ordinary(path),"Missing/unsafe pinned artifact")
    raw=path.read_bytes();need(digest(raw)==sha,"Pinned artifact drift")
    return json.loads(raw)

def auth_body():
    return {"protocol":w.v.PROTOCOL,"collection_sha256":COLLECTION_SHA,"xml_report_sha256":XML_SHA,
        "manifest_sha256":w.PIN,"reviewed_exact_script_sha256":REVIEWED,
        "scope":"11_EXISTING_V2_REVIEWED_NATIVE_SCRIPTS_ONCE_IN_PINNED_ISOLATION",
        "operator_authorization":"affirmative user continuation of explicit native execution proposal",
        "worker_image":w.v.native.worker.IMAGE_ID,"wall_seconds":15,
        "result_cap_bytes":MAX_RESULT_BYTES,"new_provider_calls_authorized":False,"candidate_repair_authorized":False}

def verified_attempt(folder,claim):
    actual=json.loads((folder/"claim.json").read_bytes())
    need(actual==claim,"Native attempt claim drift")
    p=folder/"attempt.json"
    if not p.is_file():return None
    r=json.loads(p.read_bytes())
    need(r["claim_sha256"]==digest((folder/"claim.json").read_bytes()),"Attempt claim hash drift")
    if r["capture"] is not None:
        need(json.loads((folder/"capture.json").read_bytes())==r["capture"],"Capture metadata drift")
        for k in ("stdout","stderr"):
            raw=(folder/(k+".bin")).read_bytes()
            need(len(raw)==r["capture"][k+"_bytes"] and digest(raw)==r["capture"][k+"_sha256"],"Capture drift")
    if r["result_sha256"]:
        need("CLEANUP_CONFIRMED" in r["events"] and r["status"]=="NATIVE_OUTPUT_RECOVERED","Unverified output")
        need(digest((folder/"result.ifc").read_bytes())==r["result_sha256"],"Output drift")
    else:need(not (folder/"result.ifc").exists(),"Unsealed result")
    return r

def classify_failure(r,stderr):
    """Conservative V2 ITT classification fixed before native execution.
    Definite candidate traceback, trusted missing export or budget failure:
    failed pipeline. Ambiguous host/worker/capture/cleanup: unresolved.
    """
    if "CLEANUP_CONFIRMED" not in r["events"] or "PRESTART_VERIFIED" not in r["events"]:
        return "UNRESOLVED_WORKER",None,None
    status=r["status"]
    # Candidate traceback must be attributable to the reviewed fixed script;
    # raw traceback remains private, no source text exported.
    if status=="ISOLATED_NONZERO_EXIT" and re.search(r'File "/task/solution.py", line \d+',stderr) and re.search(r'(?m)^(?:[A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception)|SystemExit):',stderr):
        return "PYTHON_CANDIDATE_EXCEPTION",False,0.0
    if status=="WORKER_TIMEOUT":return "NATIVE_TIME_LIMIT",False,0.0
    if status=="WORKER_CAPTURE_FAILED" and r["capture"] and r["capture"]["capture_exceeded"]:
        return "NATIVE_CAPTURE_LIMIT",False,0.0
    # Untrusted stderr and generic export failures cannot prove attribution.
    return "UNRESOLVED_"+status,None,None

def evaluate(approved):
    need(approved,"Explicit native execution authorization required")
    need(not NATIVE_REPORT.exists() and not SUMMARY.exists(),"Final report exists; no replay")
    collection=pinned(e.COLLECTION,COLLECTION_SHA);xml=pinned(e.XML_REPORT,XML_SHA)
    i,audited,accepted=e.audit();need(audited==collection and audited["terminal_slots"]==33,"Collection audit mismatch")
    natives={s for s in accepted if s.endswith("/I_NATIVE")}
    need(natives==set(REVIEWED) and len(natives)==11,"Reviewed roster mismatch")
    for slot in natives:
        raw=accepted[slot][1]
        need(digest(raw)==REVIEWED[slot]==collection["slots"][slot]["receipt"]["final_sha256"]==xml["results"][slot]["final_sha256"],"Reviewed bytes drift")
        preflight_generated_python(raw)
    w.v.native.check_worker()
    root=w.local_root()/"v2-native-evaluation";root.mkdir(exist_ok=True)
    need(w.live._ordinary(root),"Unsafe native evaluation root")
    auth=root/"execution-approval.json"
    if auth.exists():need(json.loads(auth.read_bytes())==auth_body(),"Execution approval drift")
    else:e.write(auth,auth_body())
    auth_sha=digest(auth.read_bytes());pins=e.reference_pins()
    records={r["task_id"]:r for r in read_tasks(e.ROOT/"data/tasks.jsonl")}
    outcomes={}
    for slot in i.order:
        if slot not in REVIEWED:continue
        tid,_=slot.split("/");item,_=i.by_slot[slot]
        env,final=accepted[slot]
        session,a=w.v.admit(item,"I_NATIVE",env)
        need(a.final_bytes==final and a.final_sha256==REVIEWED[slot],"Re-admission drift")
        folder=root/slot.replace("/","-")
        claim={"policy":POLICY,"source_sha256":item.bundle.source_sha,"reviewed_script_sha256":REVIEWED[slot],
            "image":w.v.native.worker.IMAGE_ID,"wall_seconds":15,"result_cap_bytes":MAX_RESULT_BYTES,
            "source_bytes":item.source.stat().st_size,"source_exceeds_result_cap":item.source.stat().st_size>MAX_RESULT_BYTES}
        if folder.exists():
            need(w.live._ordinary(folder),"Unsafe previous attempt")
            r=verified_attempt(folder,claim)
        else:
            r=w.v.execute_reviewed_native(item,a,REVIEWED[slot],folder)
            need(r==verified_attempt(folder,claim),"Attempt evidence mismatch")
        outcome_path=folder/"outcome.json"
        if outcome_path.is_file():
            outcome=json.loads(outcome_path.read_bytes())
            need(r is not None and outcome["attempt_sha256"]==digest((folder/"attempt.json").read_bytes()),"Outcome attempt mismatch")
        elif r is None:
            outcome={"status":"UNRESOLVED_INTERRUPTED_ATTEMPT","strict_itt":None,"itt_score":None,"compiled":False,"native_score":None,"attempt_sha256":None}
        else:
            outcome={"attempt_sha256":digest((folder/"attempt.json").read_bytes()),
                "worker_status":r["status"],"reviewed_script_sha256":REVIEWED[slot],
                "cleanup_confirmed":"CLEANUP_CONFIRMED" in r["events"],"compiled":bool(r["result_sha256"]),"native_score":None}
            if r["result_sha256"]:
                dest=folder/"result.ifc";task=records[tid];gt=e.ROOT/"data/ifc"/repo_asset_path(task["ground_truth_ifc"])
                outcome["result_ifc_sha256"]=r["result_sha256"];outcome["result_bytes"]=dest.stat().st_size
                try:
                    g=w.v.score_sealed(source=item.source,source_sha=item.bundle.source_sha,reference=gt,reference_sha=pins[tid],
                        result=dest,result_sha=r["result_sha256"],task=GraderTask(tid,task["operation"],task["target"]["entity_type"],tuple(task["target"]["guids"])))
                    measured=g["status"]=="INDEPENDENT_IFC_SCORED";invalid=g["status"]=="INVALID_OUTPUT_IFC"
                    outcome.update(status=g["status"],strict_itt=bool(g["strict_pass"]) if measured else False if invalid else None,
                        itt_score=g["final_score"] if measured else 0.0 if invalid else None,
                        native_score={k:g.get(k) for k in ("geometry","semantics","topology","final_score","strict_pass","failure_codes","metric_origin","ground_truth_ifc_sha256")})
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError,RecursionError) as ex:
                    outcome.update(status="UNRESOLVED_GRADING",strict_itt=None,itt_score=None,diagnostic=e.old.safe_reason(ex))
                    e.write(folder/"private_grading_error.json",{"error_type":type(ex).__name__,"message":str(ex)})
            else:
                stderr=(folder/"stderr.bin").read_bytes().decode("utf8",errors="replace") if (folder/"stderr.bin").is_file() else ""
                status,strict,score=classify_failure(r,stderr)
                exception=re.findall(r'(?m)^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception)):',stderr)
                outcome.update(status=status,strict_itt=strict,itt_score=score,traceback_exception=exception[-1] if exception else None)
            e.write(outcome_path,outcome)
        need(digest(item.source.read_bytes())==item.bundle.source_sha,"Original source drift")
        outcomes[slot]=outcome
        print("NATIVE",slot,outcome["status"],outcome["itt_score"],outcome.get("traceback_exception"),flush=True)
        need(r is None or "CLEANUP_CONFIRMED" in r["events"],"Unconfirmed cleanup; stop further execution")
    need(set(outcomes)==set(REVIEWED),"Missing native outcomes")
    report={"status":"V2_NATIVE_EXECUTION_AND_SCORING","manifest_sha256":w.PIN,"collection_sha256":COLLECTION_SHA,
        "xml_report_sha256":XML_SHA,"execution_approval_sha256":auth_sha,"reviewed_script_sha256":REVIEWED,
        "results":outcomes,"additional_provider_calls":0,"candidate_repair":False,"retries":0,"heldout":False,"official_equivalence":False}
    e.write(NATIVE_REPORT,report)
    return compare(collection,xml,report)

def metrics(rows,collection):
    n=len(rows);need(n>0,"Empty metrics")
    p=sum(r["strict_itt"] is True for r in rows.values());f=sum(r["strict_itt"] is False for r in rows.values());u=n-p-f
    scores=[r["itt_score"] for r in rows.values()]
    need(all(v is None or (math.isfinite(v) and 0<=v<=1) for v in scores),"Invalid score")
    lo=sum(v for v in scores if v is not None);unknown=sum(v is None for v in scores)
    return {"slots":n,"strict_pass":p,"strict_fail":f,"strict_unresolved":u,"strict_success_lower":p/n,"strict_success_upper":(p+u)/n,
        "mean_itt_score_lower":lo/n,"mean_itt_score_upper":(lo+unknown)/n,"native_ifc_outputs":sum(bool(r["compiled"]) for r in rows.values()),
        "scored":sum(r["status"]=="INDEPENDENT_IFC_SCORED" for r in rows.values()),"statuses":dict(Counter(r["status"] for r in rows.values())),
        **{k:sum(collection["slots"][s]["receipt"]["usage"][k] for s in rows) for k in ("input_tokens","output_tokens","total_tokens","reasoning_tokens")}}

def compare(collection,xml,native):
    need(set(native["results"])==set(REVIEWED),"Native roster drift")
    results=xml["results"]|native["results"];need(set(results)==set(collection["order"]) and len(results)==33,"Paired roster mismatch")
    historical=json.loads(w.v.HISTORICAL.read_bytes())
    old_results={s:r["result"] for p in (e.w.first.EVALUATION,e.w.remaining.EVALUATION) for s,r in json.loads(p.read_bytes())["results"].items()}
    need(set(old_results)==set(results),"Historical roster mismatch")
    by_arm={}
    for arm in ("D_MANAGED","I_NATIVE","D_FULL"):
        rows={s:r for s,r in results.items() if s.endswith("/"+arm)}
        v2=metrics(rows,collection);v1=historical["by_arm"][arm]
        transitions=Counter()
        def label(r):return "pass" if r["strict_itt"] is True else "fail" if r["strict_itt"] is False else "unresolved"
        for s,r in rows.items():transitions[label(old_results[s])+"->"+label(r)]+=1
        by_arm[arm]={"v1":v1,"v2":v2,"strict_transitions":dict(transitions),
            "strict_success_change_lower":v2["strict_success_lower"]-v1["strict_success_upper"],
            "strict_success_change_upper":v2["strict_success_upper"]-v1["strict_success_lower"]}
    arm_comparisons={}
    for a,b in (("D_MANAGED","I_NATIVE"),("D_FULL","I_NATIVE"),("D_MANAGED","D_FULL")):
        counts=Counter()
        for tid in {s.split("/")[0] for s in results}:
            x,y=results[tid+"/"+a],results[tid+"/"+b]
            if x["strict_itt"] is None or y["strict_itt"] is None:counts["unresolved_pair"]+=1
            elif x["strict_itt"]==y["strict_itt"]:counts["tie_pass" if x["strict_itt"] else "tie_fail"]+=1
            else:counts["a_only" if x["strict_itt"] else "b_only"]+=1
        arm_comparisons[a+"_vs_"+b]=dict(counts)
    e.old.verify_pins()
    q={"status":"V2_DEVELOPMENT_RETEST_FINAL_COMPARISON","manifest_sha256":w.PIN,"collection_sha256":COLLECTION_SHA,"xml_report_sha256":XML_SHA,
        "native_report_sha256":digest(NATIVE_REPORT.read_bytes()),"historical_result_sha256":w.v.HISTORICAL_SHA,
        "results":results,"by_arm":by_arm,"v1_total":historical["total"],"v2_total":metrics(results,collection),
        "paired_strict_comparisons":arm_comparisons,"cost":collection["cost"],"provider_calls_new":0,
        "candidate_repair":False,"heldout":False,"official_equivalence":False,
        "limitations":["same 11 development tasks, not held-out","bundled guide/compiler/diagnostic changes; V1 unresolved retained",
            "V2 common final output cap, different native vs XML time policy","independent evaluator not official",
            "confirmed candidate exceptions counted as pipeline failures; ambiguous worker/export outcomes unresolved"]}
    print("SUMMARY_SHA",e.write(SUMMARY,q),flush=True)
    print("NATIVE_SHA",digest(NATIVE_REPORT.read_bytes()),flush=True)
    print("BY_ARM",json.dumps(by_arm,sort_keys=True),flush=True)
    print("TOTAL",json.dumps(q["v2_total"],sort_keys=True),flush=True)
    print("PAIRED",json.dumps(arm_comparisons,sort_keys=True),flush=True)
    return q
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--execute-reviewed-once",action="store_true");a=ap.parse_args()
    evaluate(a.execute_reviewed_once)
