"""Read-only external receipt verification and trusted XML evaluation.
No provider calls, no arbitrary generated Python, no candidate repair.
"""
import argparse,json,sqlite3,os
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from tools import external_bim_edit_live as w
from tools import reference_transport_admission as a
from src.data.bim_edit import read_tasks,repo_asset_path
from src.runner.one_shot_text_transport import need,digest

APPROVAL_SHA="9d4be376c2a9b81830f5f0a9bb5cbe8e0bb785fdddcb6a4dba10347eda3fd7b0"
REPORT=w.s.ROOT/"reports/external_bim_edit_smoke_actual_20261201.json"
GT_SHA="2495154c416b1c654d9267e8d6833940082df4f531ffb714394ef8be660d5383"
EXPECTED_STATES=(w.d.TERMINAL[0],w.d.TERMINAL[1],w.d.TERMINAL[1])

def write(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as h:
        h.write(raw);h.flush();os.fsync(h.fileno())
    return digest(raw)

def audit():
    i=w.s.Inputs();m=w.frozen(i);root=w.local_root()
    ap=root/"approval.json";db=root/"collection.sqlite3";marker=root/"run-claimed.json"
    for path in (ap,db,marker):
        need(path.is_file() and w.live._ordinary(path),"Missing or unsafe collection artifact")
    raw=ap.read_bytes();need(digest(raw)==APPROVAL_SHA,"Original approval changed")
    auth=w.crud.loads(raw)
    need(auth["manifest_sha256"]==w.PIN and auth["source_sha256"]==w.s.SOURCE_SHA and
         auth["shared_sha256"]==m["shared_sha256"] and auth["task_id"]==w.s.TASK and
         auth["approved_scope"]=="ONE_PUBLIC_BIM_EDIT_TASK_THREE_ARM_COLLECTION_ONLY" and
         auth["max_token_cost_usd"]=="0.15" and auth["authorize_collection"] is True and
         auth["authorize_masked_public_observation_transfer"] is True and
         auth["authorize_candidate_execution"] is False,"Approval mismatch")
    need(marker.read_bytes()==w.d.render({"mode":w.MODE,"manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA}).encode(),"Claim mismatch")
    l=object.__new__(w.Ledger);l.inputs=i;l.requests=i.requests;l.approval_sha=APPROVAL_SHA
    l._receipt_cache={};l.policy=l._policy_body()
    rows={};accepted={}
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");c.execute("BEGIN")
        slots=l._validate(c)
        need(tuple(r["state"] for r in slots)==EXPECTED_STATES and tuple(r["arm"] for r in slots)==w.s.ORDER and
             all(r["held_micro"]==0 and r["claim_sha"] is None for r in slots),"Unexpected terminal state")
        for tab in ("count_artifacts","response_artifacts"):
            need(c.execute("SELECT COUNT(*) FROM "+tab).fetchone()[0]==3,"Artifact inventory mismatch")
        for r in slots:
            arm=r["arm"];rec=json.loads(r["receipt"])
            ca=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(arm,)).fetchone()
            ra=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(arm,)).fetchone()
            body=w.crud.loads(ra["body"])
            need(body["status"]=="completed","Incomplete provider response")
            messages=[x for x in body["output"] if x["type"]=="message"]
            need(len(messages)==1 and len(messages[0]["content"])==1,"Message inventory")
            env=messages[0]["content"][0]["text"].encode("utf8")
            need(digest(env)==rec["submission_sha256"],"Submission hash changed")
            stage="EXACT_ENVELOPE";diag=None;final=None
            try:
                base=i.bundle.base(arm)
                candidate=a.exact.apply(arm,base,env,expected_base_sha=digest(base))
                if arm=="D_FULL":
                    stage="VISIBLE_ANCHOR"
                    obj=w.crud.loads(env);visible=i.views["full.xml"].decode("utf8")
                    need(all(h["old"] and h["old"] in visible and
                        "WITHHELD metadata" not in h["old"] and "WITHHELD metadata" not in h["new"]
                        for h in obj["edits"]),"Anchor includes withheld record")
                stage="PYTHON_PREFLIGHT" if arm=="I_NATIVE" else "XML_VALIDATION"
                sess=a.native_session("exact") if arm=="I_NATIVE" else a.FactorialDocument(
                    arm,i.source,source_sha=w.s.SOURCE_SHA,transport="exact")
                admitted=sess.submit(env)
                need(admitted.final_bytes==candidate,"Final bytes mismatch")
                if arm=="D_FULL":w.s.protected_graph_unchanged(base,candidate,i.protected_ids)
                final=candidate
            except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,UnicodeError,RecursionError) as ex:
                # Only known fixed diagnostics; no model content or source metadata exported.
                known={"Unsafe Python identifier","BIM object cannot be hidden in resources"}
                diag={"stage":stage,"error_type":type(ex).__name__,"reason":str(ex) if str(ex) in known else "Other validation rejection"}
            need((final is not None)==(r["state"]==w.d.TERMINAL[0]),"Replay differs from receipt")
            if final is not None:
                need(digest(final)==rec["final_sha256"],"Final text hash changed")
                accepted[arm]=(env,final)
            rows[arm]={"request_sha256":r["request_sha"],"count_request_sha256":r["count_sha"],
                       "count_body_sha256":ca["body_sha"],"response_body_sha256":ra["body_sha"],
                       "provider_status":body["status"],"receipt":rec,"rejection_diagnostic":diag}
    need(set(accepted)=={"D_MANAGED"},"No generated Python execution permitted")
    total=sum(x["receipt"]["estimated_total_with_count_contingency_micro_usd"] for x in rows.values())
    need(total==94271 and len({x["receipt"]["response_id_sha256"] for x in rows.values()})==3,"Accounting mismatch")
    return i,rows,accepted,{"rounded_accounted_micro_usd":total,
      "generation_cost_estimate_usd":str(sum(Decimal(x["receipt"]["estimated_generation_cost_usd"]) for x in rows.values())),
      "count_request_contingency_usd":str(sum(Decimal(x["receipt"]["count_request_contingency_usd"]) for x in rows.values())),
      "remaining_reserve_micro_usd":0,"invoice_reconciled":False}

def evaluate(i,rows,accepted,cost):
    # One exclusive evaluation claim, no code execution, only existing trusted compiler.
    need(not REPORT.exists(),"Report already exists; no evaluation replay")
    root=w.local_root()/"trusted-xml-evaluation-v1";root.mkdir(exist_ok=False)
    arm="D_MANAGED";env,final=accepted[arm]
    claim={"manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA,"source_sha256":w.s.SOURCE_SHA,
           "response_body_sha256":rows[arm]["response_body_sha256"],"final_sha256":digest(final),
           "submission_sha256":digest(env),"generated_python_executed":False,"candidate_repair":False}
    write(root/"claim.json",claim)
    results={a:{"status":"SUBMISSION_REJECTED","strict_itt":False,
                "itt_score":0.0,"native_score":None,"compiled":False}
             for a in w.s.ORDER if a not in accepted}
    dest=root/"result.ifc";stage="XML_COMPILE"
    try:
        doc=a.FactorialDocument(arm,i.source,source_sha=w.s.SOURCE_SHA,transport="exact")
        need(doc.submit(env).final_bytes==final,"Original accepted text changed")
        doc.compile_accepted(dest)
        output_sha=digest(dest.read_bytes())
        stage="GRADING"
        # Grader-only source/target loaded after candidate persistence.
        row=next(x for x in read_tasks(w.s.ROOT/"data/tasks.jsonl") if x["task_id"]==w.s.TASK)
        gt=w.s.ROOT/"data/ifc"/repo_asset_path(row["ground_truth_ifc"])
        need(digest(gt.read_bytes())==GT_SHA,"Reference IFC drift")
        from src.evaluation.bim_edit_scorer import score_ifc_result,GraderTask
        task=GraderTask(w.s.TASK,row["operation"],row["target"]["entity_type"],tuple(row["target"]["guids"]))
        score=score_ifc_result(source_ifc=i.source,ground_truth_ifc=gt,result_ifc=dest,task=task)
        need(digest(dest.read_bytes())==output_sha and digest(gt.read_bytes())==GT_SHA,"Candidate or reference changed")
        measured=score["status"]=="INDEPENDENT_IFC_SCORED"
        results[arm]={"status":score["status"],"strict_itt":bool(score["strict_pass"]) if measured else None,
            "itt_score":score["final_score"] if measured else None,"compiled":True,"result_ifc_sha256":output_sha,
            "native_score":{k:score.get(k) for k in ("geometry","semantics","topology","final_score","strict_pass","failure_codes","metric_origin","ground_truth_ifc_sha256")}}
    except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError) as ex:
        # A compiler rejection counts as failure; ambiguous grader/IO errors remain unresolved.
        known=stage=="XML_COMPILE" and isinstance(ex,(ValueError,RuntimeError)) and not any(t in str(ex).lower() for t in ("deadline","timeout","source drift","source changed","source sha","result path","already consumed"))
        results[arm]={"status":"XML_COMPILER_REJECTED" if known else "UNRESOLVED",
            "strict_itt":False if known else None,"itt_score":0.0 if known else None,
            "compiled":dest.exists(),"native_score":None,"stage":stage,"error_type":type(ex).__name__}
    need(digest(i.source.read_bytes())==w.s.SOURCE_SHA,"Original changed")
    report={"status":"ACTUAL_EXTERNAL_ONE_TASK_THREE_ARM_EVALUATED","task_id":w.s.TASK,
        "manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA,"source_sha256":w.s.SOURCE_SHA,
        "model":w.p.MODEL,"order":list(w.s.ORDER),"slots":rows,"results":results,"cost":cost,
        "actual_generation_calls":3,"actual_count_calls":3,"additional_provider_calls":0,"retries":0,
        "candidate_repair":False,"generated_python_executions":0,"official_equivalence":False,
        "metric_origin":"independent-reimplementation","independent_external_tasks":1,
        "limitations":["one developer-exposed original task, not blinded or representative",
          "shared metadata-masked observations; original source local",
          "rejected submissions have zero ITT score, not a native grader measurement",
          "native preflight is part of the tested workflow",
          "official executable not reproduced; no published-score equivalence"]}
    write(root/"evaluation.json",report)
    print("REPORT_SHA256",write(REPORT,report),flush=True)
    print("RESULTS",json.dumps(results,sort_keys=True),flush=True)
    print("COST",json.dumps(cost,sort_keys=True),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("--evaluate-trusted-xml",action="store_true");args=p.parse_args()
    i,rows,accepted,cost=audit()
    print("VERIFIED",json.dumps({k:{"receipt":v["receipt"],"rejection":v["rejection_diagnostic"]} for k,v in rows.items()},sort_keys=True),flush=True)
    if args.evaluate_trusted_xml:evaluate(i,rows,accepted,cost)

if __name__=="__main__":main()
