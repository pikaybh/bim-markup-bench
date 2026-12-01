"""Read-only audit and exact-receipt evaluation of actual 36-slot OWN run.
No provider calls, no repairs, no arbitrary generated-code admission.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal
import argparse,json,sqlite3,os
from tools import creation_guidance_ablation_live as w
from tools import creation_guidance_isolated_controls as controls
from src.runner.one_shot_text_transport import need,digest,apply_text_submission
from src.imperative_control.tool_policy import preflight_generated_python
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument
from src.runner.generated_candidate import _recover_ifc,candidate_content_sha256

APPROVAL_SHA="3cef6af9add05578f6bad2f6fd4ba039dc70232aaf180d351a760d167e37c7ea"
COLLECTION=w.ROOT/"reports/g3_creation_guidance_actual_collection_20261201.json"
EVALUATION=w.ROOT/"reports/g3_creation_guidance_actual_evaluation_20261201.json"
DIR="evaluation-actual-guidance-v1"
# Reviewed exact text from the actual immutable receipts; no semantic edits.
SCRIPT_SHA={
"OWN-GUIDE-PAIR-001/clarified/I_NATIVE":"9fc9b97bdee4ed188fca2bc2ceae8f083db16266cc438b7ae4a31701859964fe",
"OWN-GUIDE-PAIR-001/baseline/I_NATIVE":"5d7b3967a34b36039273640cf01ef9a9fece83622883abf2b4259e3bcf6ec4e4",
"OWN-GUIDE-PAIR-002/clarified/I_NATIVE":"7867b7e66230b17df88a0d77b78c76ccd3ec5b0892abf1ce5947e91ac4f92204",
"OWN-GUIDE-PAIR-002/baseline/I_NATIVE":"7d9e7b37e101167d8366a317e8d1e178a5a1c62ef51e4a22306f1aeafaee7559",
"OWN-GUIDE-PAIR-003/baseline/I_NATIVE":"43fd67ed35419e548548fa75f70fdf9a4333bac80a0e952e0b97b697d4fe6938",
"OWN-GUIDE-PAIR-004/baseline/I_NATIVE":"e3b2bc0c0f904e30efcc3c228e484c26743a317e926f2a644b610e36e46e939a",
"OWN-GUIDE-PAIR-004/clarified/I_NATIVE":"e625d5b1c374b7b1f13ab6cc8bcc9427c2ecebddfedf7ea3955e8bb95845d980",
"OWN-GUIDE-PAIR-005/baseline/I_NATIVE":"f5a3d381501b8f65bb1dc0bd1af052112d9b5fa1ba4e76b6e98c705b95cf03d9",
"OWN-GUIDE-PAIR-005/clarified/I_NATIVE":"f42060b6a03fc85af73e4751b10bca5a9fef71a12db931b94374fd80b21db893",
"OWN-GUIDE-PAIR-006/baseline/I_NATIVE":"7d55b2b6091e4e1f4b1a7b1bb7dfbb83255dce774d0840ac4966ba5d484f6288",
}

def write(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return digest(raw)

def read_actual(folder):
    i=w.off.Inputs(folder);i.verify()
    root=w.local_root();ap=root/"approval.json";db=root/"collection.sqlite3"
    for p in (ap,db,root/"run-claimed.json"):
        need(p.is_file() and w.live._ordinary(p),"Unsafe or missing collection file")
    need(digest(ap.read_bytes())==APPROVAL_SHA,"Approval drift")
    l=object.__new__(w.Ledger)
    l.inputs=i;l.order=i.order;l.requests=i.requests;l.approval_sha=APPROVAL_SHA;l.policy=l._policy_body()
    need((root/"run-claimed.json").read_bytes()==w.d.render({"mode":w.MODE,"manifest_sha256":w.PIN,
        "approval_sha256":APPROVAL_SHA}).encode(),"Run claim mismatch")
    rows={};submissions={}
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");c.execute("BEGIN")
        slots=l._validate(c)
        need(len(slots)==36 and all(r["state"] in w.d.TERMINAL and r["held_micro"]==0 and r["claim_sha"] is None for r in slots),"Incomplete collection")
        for tab in ("count_artifacts","response_artifacts"):
            need(c.execute("SELECT COUNT(*) FROM "+tab).fetchone()[0]==36,"Receipt inventory mismatch")
        for r in slots:
            slot=r["arm"];task,variant,arm=slot.split("/")
            rec=json.loads(r["receipt"])
            ca=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
            ra=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
            body=w.crud.loads(ra["body"])
            env=final=None;diagnostic=None
            if body["status"]=="completed":
                stage="RESPONSE_ENVELOPE"
                try:
                    msg=[x for x in body["output"] if x["type"]=="message"]
                    need(len(msg)==1 and msg[0]["role"]=="assistant" and msg[0]["status"]=="completed","Expected one completed assistant message")
                    content=msg[0]["content"]
                    need(len(content)==1 and content[0]["type"]=="output_text","Expected one text item")
                    env=content[0]["text"].encode("utf8")
                    stage="TEXT_EDIT_ENVELOPE"
                    candidate=apply_text_submission(arm,i.bundles[slot].base(arm),env)
                    stage="PYTHON_PREFLIGHT" if arm=="I_NATIVE" else "XML_SUBMISSION_VALIDATION"
                    if arm=="I_NATIVE":preflight_generated_python(candidate)
                    else:
                        doc=OfflineDeclarativeDocument(arm,i.sources[slot],source_sha=i.bundles[slot].source_sha)
                        need(doc.base==i.bundles[slot].base(arm),"Base drift")
                        need(doc.submit(env).final_bytes==candidate,"Accepted bytes mismatch")
                    final=candidate
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,UnicodeError) as e:
                    diagnostic={"stage":stage,"error_type":type(e).__name__,"reason":str(e)[:240]}
            need((final is not None)==(r["state"]==w.d.TERMINAL[0]),"Submission replay disagrees with original receipt")
            if env is not None and "submission_sha256" in rec:need(digest(env)==rec["submission_sha256"],"Envelope drift")
            if final is not None:need(digest(final)==rec["final_sha256"],"Final text drift")
            rows[slot]={"task_id":task,"variant":variant,"arm":arm,"source_sha256":i.entries[slot]["source_sha256"],
                "generation_request_sha256":r["request_sha"],"count_request_sha256":r["count_sha"],
                "count_body_sha256":ca["body_sha"],"generation_body_sha256":ra["body_sha"],
                "provider_status":body["status"],"provider_model":body["model"],
                "provider_created_at_unix":body.get("created_at"),"receipt":rec,"rejection_diagnostic":diagnostic}
            submissions[slot]=(env,final)
    by={}
    for v in ("baseline","clarified"):
        for a in ("D_FULL","D_MANAGED","I_NATIVE"):
            rr=[r["receipt"] for r in rows.values() if r["variant"]==v and r["arm"]==a]
            by[v+"/"+a]={"slots":len(rr),"validated":sum(r["status"]==w.d.TERMINAL[0] for r in rr),
                **{k:sum(r["usage"][k] for r in rr) for k in ("input_tokens","output_tokens","total_tokens","reasoning_tokens")}}
    recs=[r["receipt"] for r in rows.values()]
    total=sum(r["estimated_total_with_count_contingency_micro_usd"] for r in recs)
    need(total==71821 and len({r["response_id_sha256"] for r in recs})==36,"Final settlement mismatch")
    report={"status":"ACTUAL_36_SLOT_COLLECTION_VERIFIED","manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA,
      "model":w.p.MODEL,"order":list(i.order),"slots":rows,"by_condition":by,
      "real_generation_requests":36,"real_count_requests":36,"retries":0,
      "rounded_budget_accounted_micro_usd":total,"approved_token_budget_usd":"0.30",
      "generation_cost_estimate_usd":str(sum(Decimal(r["estimated_generation_cost_usd"]) for r in recs)),
      "count_request_contingency_usd":str(sum(Decimal(r["count_request_contingency_usd"]) for r in recs)),
      "invoice_reconciled":False,"remaining_reserved_micro_usd":0,
      "candidate_execution_authorized":False,"official_tasks_scored":0,"additional_provider_calls":0}
    return i,report,submissions

def bind_native(slot,final,record,collection_sha):
    need(slot in SCRIPT_SHA and record["arm"]=="I_NATIVE" and record["receipt"]["status"]==w.d.TERMINAL[0],
         "Unknown reviewed actual slot")
    need(digest(COLLECTION.read_bytes())==collection_sha,"Collection report changed")
    pinned=w.crud.loads(COLLECTION.read_bytes())["slots"][slot]
    need(pinned==record and candidate_content_sha256(final)==record["receipt"]["final_sha256"]==SCRIPT_SHA[slot],
         "Actual script/source receipt mismatch")
    preflight_generated_python(final)

def evaluate_slot(i,slot,rec,env,final,folder,collection_sha):
    if final is None:
        return {"status":"SUBMISSION_REJECTED","itt_success":False,"executed":False,
                "reason":rec["rejection_diagnostic"]}
    task,variant,arm=slot.split("/")
    case=next(c for c in controls.a.cases() if c["id"]==task)
    entry=next(e for e in json.loads(controls.a.MANIFEST.read_bytes())["cases"] if e["task_id"]==task)
    source=i.sources[slot]
    need(digest(source.read_bytes())==entry["source_sha256"]==rec["source_sha256"],"Source pin")
    stage="ADMISSION";executed=False
    try:
        if arm=="I_NATIVE":
            bind_native(slot,final,rec,collection_sha)
            controls.check_worker()
            inp=folder/"input";inp.mkdir()
            inputfile=inp/"input.ifc";inputfile.write_bytes(source.read_bytes())
            taskdir=folder/"task";taskdir.mkdir()
            code=taskdir/"solution.py";code.write_bytes(final)
            stage="ISOLATED_PYTHON_EXECUTION"
            raw=controls.worker.isolated_run(["/opt/ifc_worker/run_candidate.py"],
                         {"/input":inp,"/task":taskdir},candidate=True,wall_seconds=15)
            executed=True
            output=_recover_ifc(raw)
            need(digest(code.read_bytes())==SCRIPT_SHA[slot] and digest(inputfile.read_bytes())==entry["source_sha256"],"Candidate mount drift")
        else:
            doc=OfflineDeclarativeDocument(arm,source,source_sha=entry["source_sha256"])
            need(doc.base==i.bundles[slot].base(arm) and doc.submit(env).final_bytes==final,"Submission drift")
            stage="XML_COMPILE"
            dest=folder/"compiled.ifc";doc.compile_accepted(dest)
            executed=True;output=dest.read_bytes()
        stage="NATIVE_GRADING"
        grade=controls.grade(case,entry,source,output,folder/"grade")
        passed=grade["grade"]["status"]=="OWN_CRUD_NATIVE_PASS"
        return {"status":"PASS" if passed else "NATIVE_GRADE_REJECTED","itt_success":passed,
                "executed":True,**grade}
    except (ValueError,RuntimeError,OSError,KeyError) as e:
        # Compiler's explicit content rejection differs from worker/IO/admission blocks.
        # Uncertain infrastructure errors remain unresolved, never silently scored.
        reason=str(e)[:240]
        known=(stage=="XML_COMPILE" and isinstance(e,(ValueError,RuntimeError)) and not
               any(x in reason.lower() for x in ("deadline","timeout","source pin","source drift","source changed","result path","already consumed")))
        return {"status":"XML_COMPILER_REJECTED" if known else "UNRESOLVED_EXECUTION_OR_ENVIRONMENT",
                "itt_success":False if known else None,"executed":executed,"stage":stage,
                "error_type":type(e).__name__,"reason":reason}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--write-collection",action="store_true")
    ap.add_argument("--evaluate",action="store_true");ap.add_argument("--collection-sha256")
    args=ap.parse_args()
    with TemporaryDirectory(prefix="own-guidance-actual-inputs-") as t:
        i,report,submissions=read_actual(Path(t))
        if args.write_collection:
            need(not args.evaluate,"Separate audit and evaluation")
            print("COLLECTION_SHA256",write(COLLECTION,report),flush=True)
        print(json.dumps(report["by_condition"],sort_keys=True),flush=True)
        if not args.evaluate:return 0
        need(args.collection_sha256 is not None and digest(COLLECTION.read_bytes())==args.collection_sha256
             and w.crud.loads(COLLECTION.read_bytes())==report,"Frozen collection report mismatch")
        native={s for s,(_,f) in submissions.items() if s.endswith("/I_NATIVE") and f is not None}
        need(native==set(SCRIPT_SHA),"Reviewed roster mismatch")
        for s in native:bind_native(s,submissions[s][1],report["slots"][s],args.collection_sha256)
        controls.check_worker()
        root=w.local_root()/DIR;root.mkdir(exist_ok=False)
        result={}
        for slot in i.order:
            rec=report["slots"][slot];env,final=submissions[slot]
            folder=root/slot.replace("/","-");folder.mkdir()
            claim={"slot":slot,"collection_sha256":args.collection_sha256,
                   "source_sha256":rec["source_sha256"],"response_sha256":rec["generation_body_sha256"],
                   "final_sha256":rec["receipt"].get("final_sha256"),"candidate_repair":False}
            write(folder/"claim.json",claim)
            row=evaluate_slot(i,slot,rec,env,final,folder,args.collection_sha256)
            result[slot]={"claim":claim,"result":row,"usage":rec["receipt"]["usage"]}
            write(folder/"result.json",result[slot])
            print(slot,json.dumps(row,sort_keys=True),flush=True)
        i.verify()
        out={"status":"ACTUAL_36_SLOT_EVALUATED","collection_sha256":args.collection_sha256,
             "manifest_sha256":w.PIN,"model":w.p.MODEL,"slots":36,"candidate_repair":False,
             "additional_provider_calls":0,"official_tasks_scored":0,"shared_isolated_native_grader":True,
             "matched_execution_runtime":False,"results":result,
             "passed":sum(r["result"]["itt_success"] is True for r in result.values()),
             "failed":sum(r["result"]["itt_success"] is False for r in result.values()),
             "unresolved":sum(r["result"]["itt_success"] is None for r in result.values())}
        print("EVALUATION_SHA256",write(EVALUATION,out),flush=True)
        print("SUMMARY",out["passed"],out["failed"],out["unresolved"],flush=True)
    return 0

if __name__=="__main__":raise SystemExit(main())
