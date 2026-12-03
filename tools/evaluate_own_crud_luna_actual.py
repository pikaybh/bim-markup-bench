"""One local evaluation of the nine immutable actual OWN CRUD receipts.

No provider clients or collection approval changes. Retain the rejected
submission in ITT. Only three separately reviewed Python hashes admitted.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from time import monotonic
import json,sqlite3,os
from src.runner import own_crud_live_collection as w
from src.runner import own_crud_isolated_worker as worker
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_live_collection as live
from src.runner.one_shot_text_transport import digest,need,apply_text_submission
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument
from tools.calibrate_own_crud_cohort import evaluate

REPORT=w.ROOT/"reports/g3_own_crud_luna_actual_collection_20261130.json"
PIN=worker.ACTUAL_REPORT_SHA
DIR="evaluation-actual-crud-v1"

def inputs(folder,db):
    raw=REPORT.read_bytes()
    need(digest(raw)==PIN,"Collection report changed")
    report=w.loads(raw)
    i=w.Inputs(folder);i.verify()
    need(report["order"]==list(i.order) and report["manifest_sha256"]==w.PROPOSAL_SHA
         and report["cohort_sha256"]==w.PIN and report["real_generation_requests"]==9
         and report["retries"]==0,"Wrong collection report")
    rows={};seen=[]
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON")
        slots=c.execute("SELECT * FROM slots ORDER BY ordinal").fetchall()
        need(tuple(r["arm"] for r in slots)==i.order,"Wrong slot roster")
        need(c.execute("SELECT COUNT(*) FROM evaluation_artifacts").fetchone()[0]==0,"Unexpected collection evaluation")
        for r in slots:
            slot=r["arm"];task,arm=slot.split("/");expected=report["slots"][slot]
            ca=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
            ra=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
            need(ca is not None and ra is not None and r["state"] in d.TERMINAL and
                 digest(ca["body"])==ca["body_sha"]==expected["count_body_sha256"] and
                 digest(ra["body"])==ra["body_sha"]==expected["generation_body_sha256"] and
                 ca["request_sha"]==r["count_sha"]==i.entries[slot]["count_request_sha256"]==expected["count_request_sha256"] and
                 ra["request_sha"]==r["request_sha"]==i.entries[slot]["request_sha256"]==expected["generation_request_sha256"] and
                 w.loads(ca["body"])["input_tokens"]==r["count"],"Raw receipt identity mismatch")
            rec=live.priced_receipt(i.bundles[slot],arm,r["count"],ra["body"],seen,source=i.sources[slot])
            need(rec==json.loads(r["receipt"])==expected["receipt"] and rec["status"]==r["state"]
                 and rec["response_id_sha256"]==r["response_sha"] and r["accounted_micro"]==
                 rec["estimated_total_with_count_contingency_micro_usd"],"Receipt mismatch")
            seen.append(rec["response_id_sha256"])
            envelope=final=None
            if r["state"]==d.TERMINAL[0]:
                msg=next(x for x in w.loads(ra["body"])["output"] if x["type"]=="message")
                envelope=msg["content"][0]["text"].encode("utf8")
                final=apply_text_submission(arm,i.bundles[slot].base(arm),envelope)
                need(digest(envelope)==rec["submission_sha256"] and digest(final)==rec["final_sha256"],
                     "Submission pin mismatch")
                if arm=="I_NATIVE":worker.bind_actual(task,final,digest(final))
            rows[slot]=(rec,envelope,final)
    return i,rows

def write(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return digest(raw)

def evaluate_slot(i,slot,rec,envelope,final,folder):
    task,arm=slot.split("/")
    if rec["status"]!=d.TERMINAL[0]:
        return {"status":"SUBMISSION_REJECTED","itt_success":False,"executed":False,
                "reason":"Previously rejected by frozen submission validator"}
    start=monotonic()
    result={"status":"EXECUTION_OR_ENVIRONMENT_FAILED","itt_success":False,"executed":False}
    try:
        with TemporaryDirectory(prefix=".slot-",dir=folder) as t:
            dest=Path(t)/"result.ifc"
            if arm=="I_NATIVE":
                evidence=worker.run_reviewed_actual(task,final,digest(final),dest)
                result["worker"]=evidence
                result["executed"]=True
                if evidence["status"]=="ACTUAL_NATIVE_GRADE_REJECTED":
                    result.update(status="NATIVE_GRADE_REJECTED",grade=evidence["grade"])
                else:
                    need(evidence["status"]=="ISOLATED_REVIEWED_ACTUAL_PASS","Unexpected worker result")
                    result.update(status="PASS",itt_success=True,grade=evidence["grade"])
            else:
                doc=OfflineDeclarativeDocument(arm,i.sources[slot],source_sha=i.bundles[slot].source_sha)
                need(doc.base==i.bundles[slot].base(arm),"Source observation mismatch")
                accepted=doc.submit(envelope)
                need(accepted.final_bytes==final,"Accepted text mismatch")
                doc.compile_accepted(dest)
                result["executed"]=True
                grade=evaluate(task,i.sources[slot],dest)
                passed=grade["status"]=="OWN_CRUD_NATIVE_PASS"
                result.update(status="PASS" if passed else "NATIVE_GRADE_REJECTED",itt_success=passed,grade=grade)
            if result["itt_success"]:
                result["result_sha256"]=digest(dest.read_bytes())
                if arm=="I_NATIVE":need(result["result_sha256"]==evidence["result_sha256"],"Native result drift")
                os.link(dest,folder/(task+"-"+arm+".ifc"))
    except (ValueError,RuntimeError,OSError) as exc:
        result.update(status="EXECUTION_OR_ENVIRONMENT_FAILED",itt_success=False,error_type=type(exc).__name__,reason=str(exc)[:240])
    result["elapsed_seconds"]=round(monotonic()-start,3)
    return result

def run():
    root=w.local_root()
    folder=root/DIR
    with TemporaryDirectory(prefix="own-crud-actual-inputs-") as t:
        i,rows=inputs(Path(t),root/"collection.sqlite3")
        need(worker.verify_local_own_worker(worker.IMAGE_ID).status==
             "READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON","Worker not ready")
        folder.mkdir(exist_ok=False)
        result={}
        for slot in i.order:
            rec,envelope,final=rows[slot]
            task,arm=slot.split("/")
            name=task+"-"+arm
            claim={"slot":slot,"collection_report_sha256":PIN,"source_sha256":i.entries[slot]["source_sha256"],
                   "submission_sha256":rec.get("submission_sha256"),"final_sha256":rec.get("final_sha256"),
                   "original_receipt_status":rec["status"],"provider_calls":0,"candidate_repair":False}
            write(folder/(name+".claim.json"),claim)
            row=evaluate_slot(i,slot,rec,envelope,final,folder)
            result[slot]={"claim":claim,"result":row,"usage":rec["usage"]}
            write(folder/(name+".result.json"),result[slot])
            print(slot,json.dumps(row,sort_keys=True),flush=True)
        i.verify()
        by_arm={}
        for a in ("D_FULL","D_MANAGED","I_NATIVE"):
            rr=[r for k,r in result.items() if k.endswith("/"+a)]
            by_arm[a]={"slots":len(rr),"passed":sum(r["result"]["itt_success"] for r in rr),
                       "input_tokens":sum(r["usage"]["input_tokens"] for r in rr),
                       "output_tokens":sum(r["usage"]["output_tokens"] for r in rr)}
        report={"status":"ACTUAL_NINE_SLOT_ITT_EVALUATED","collection_report_sha256":PIN,
                "manifest_sha256":w.PROPOSAL_SHA,"cohort_sha256":w.PIN,"model":w.p.MODEL,
                "additional_provider_calls":0,"additional_api_cost_usd":"0","candidate_repair":False,
                "official_tasks_scored":0,"runtime_environment_matched":False,
                "native_admission":"EXACT_THREE_REVIEWED_SCRIPT_HASHES_ONLY",
                "passed":sum(r["result"]["itt_success"] for r in result.values()),"slots":9,
                "by_arm":by_arm,"results":result}
        h=write(folder/"summary.json",report)
        print("SUMMARY_SHA256",h,json.dumps(by_arm),flush=True)
    return 0

if __name__=="__main__":raise SystemExit(run())
