"""Read-only audit and one-shot evaluation of remaining eight external tasks.
No provider request, no repair, exact reviewed native code only in isolated worker.
"""
import argparse,ast,json,os,sqlite3
from pathlib import Path
from contextlib import closing
from decimal import Decimal
from tools import external_bim_edit_remaining24 as w
from tools import reference_transport_admission as a
from src.runner.one_shot_text_transport import need,digest
from src.data.bim_edit import read_tasks,repo_asset_path
from src.imperative_control.tool_policy import preflight_generated_python
from src.runner.generated_candidate import _recover_ifc,candidate_content_sha256
from tools import creation_guidance_isolated_controls as controls

ROOT=w.c.s.ROOT
APPROVAL_SHA="7e17f3298489c388525eb3170f20d8833182de918f64456cc360dff241a4c436"
SCOPE_SHA="4359f4713788d48293cbedb651f2785203cca5d46b82e5d83e8f965fa115e86c"
COLLECTION=ROOT/"reports/external_bim_edit_remaining24_collection_20261201.json"
EVALUATION=ROOT/"reports/external_bim_edit_remaining24_evaluation_20261201.json"
SCRIPT_SHA={'SLB-CRE-SPA-A-001/I_NATIVE': '8948506020bdd72522a79e277e3c0862a265721c4c0bb74f3913246bba130a2a', 'DOR-CRE-TOP-A-002/I_NATIVE': '5dce38e4017e15d9e1ae1d26ac3963bc3a641715b6105c44a3683d5a511bf5b8', 'ROM-CRE-TOP-A-002/I_NATIVE': '7cfcf27c457c7bfead055a134e790243c1cb656ea09f32a3d18c9128b00b25e3', 'ROM-DEL-DIR-A-001/I_NATIVE': '71addc8ad9df0923cd2fbb825539c6398a058907937764a76687d5711113a4b8', 'COL-DEL-SPA-A-001/I_NATIVE': '6904e653eafb637ef44ce2933243823e8655f59b773bea5ff2d4b254dc2b5217', 'ROM-UPD-SPA-A-001/I_NATIVE': 'cfa46eac50e4e5c8f8dd39b950aff645702369ade297ed96d129a235d50563bf', 'ROM-UPD-TOP-A-003/I_NATIVE': '4463f718b5a134aeb0a857bcd0ecc38659f23b68554aeab41d429844b5b9c2a4'}
GT_IDENTITY=ROOT/"reports/external_bim_edit_remaining24_gt_identity_20261201.json"
GT_IDENTITY_SHA="2fb189a6f3b37ebb103416a50605d9810ae573c77e1b09423d3d0f6a7ed9dc58"

def write(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as h:
        h.write(raw);h.flush();os.fsync(h.fileno())
    return digest(raw)

def audit():
    i=w.Inputs();need(i.scope_sha==SCOPE_SHA,"Scope drift")
    root=w.local_root();ap=root/"approval.json";db=root/"collection.sqlite3";marker=root/"run-claimed.json"
    for path in (ap,db,marker):need(path.is_file() and w.live._ordinary(path),"Unsafe or missing original artifact")
    raw=ap.read_bytes();need(digest(raw)==APPROVAL_SHA,"Original approval drift")
    auth=w.c.crud.loads(raw)
    need(auth["scope_sha256"]==SCOPE_SHA and auth["screen_sha256"]==w.c.SCREEN_SHA and
         auth["publisher_identity_sha256"]==w.c.RIGHTS_SHA and auth["approved_scope"]==w.SCOPE and
         auth["max_token_cost_usd"]=="1.50" and auth["authorize_collection"] is True and
         auth["authorize_masked_public_observation_transfer"] is True and auth["authorize_candidate_execution"] is False,
         "Approval scope mismatch")
    need(marker.read_bytes()==w.d.render({"mode":w.MODE,"manifest_sha256":w.c.SCREEN_SHA,
         "scope_sha256":SCOPE_SHA,"approval_sha256":APPROVAL_SHA}).encode(),"Claim mismatch")
    l=object.__new__(w.Ledger);l.inputs=i;l.order=i.order;l.requests=i.requests;l.approval_sha=APPROVAL_SHA
    l._receipt_cache={};l.policy=l._policy_body()
    rows={};accepted={}
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");c.execute("BEGIN")
        slots=l._validate(c)
        need(len(slots)==24 and all(r["state"] in w.d.TERMINAL and r["held_micro"]==0 and r["claim_sha"] is None for r in slots),"Not all 24 terminal")
        for tab in ("count_artifacts","response_artifacts"):
            need(c.execute("SELECT COUNT(*) FROM "+tab).fetchone()[0]==24,"Artifact inventory mismatch")
        for r in slots:
            slot=r["arm"];item,arm=i.by_slot[slot];rec=json.loads(r["receipt"])
            ca=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
            ra=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
            body=w.c.crud.loads(ra["body"])
            env=None;final=None;diag=None
            if body["status"]=="completed":
                stage="RESPONSE_ENVELOPE"
                try:
                    msgs=[x for x in body["output"] if x["type"]=="message"]
                    need(len(msgs)==1 and len(msgs[0]["content"])==1 and msgs[0]["content"][0]["type"]=="output_text","Expected one text item")
                    env=msgs[0]["content"][0]["text"].encode("utf8")
                    if "submission_sha256" in rec:need(digest(env)==rec["submission_sha256"],"Submission hash mismatch")
                    base=item.bundle.base(arm)
                    if arm=="D_FULL":
                        stage="VISIBLE_ANCHOR"
                        obj=w.c.crud.loads(env);visible=item.views["full.xml"].decode("utf8")
                        need(all(h["old"] and h["old"] in visible and "WITHHELD metadata" not in h["old"] and
                          "WITHHELD metadata" not in h["new"] for h in obj["edits"]),"Anchor includes withheld record")
                    stage="EXACT_ENVELOPE"
                    candidate=a.exact.apply(arm,base,env,expected_base_sha=digest(base))
                    stage="PYTHON_PREFLIGHT" if arm=="I_NATIVE" else "XML_VALIDATION"
                    sess=a.native_session("exact") if arm=="I_NATIVE" else a.FactorialDocument(
                        arm,item.source,source_sha=item.bundle.source_sha,transport="exact")
                    admitted=sess.submit(env)
                    need(admitted.final_bytes==candidate,"Final bytes mismatch")
                    if arm=="D_FULL":w.c.s.protected_graph_unchanged(base,candidate,item.protected_ids)
                    final=candidate
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,UnicodeError,RecursionError) as ex:
                    # Only fixed generic reason, never source/response text.
                    known={"Unsafe Python identifier","BIM object cannot be hidden in resources",
                           "Unapproved Python module import","Anchor includes withheld record",
                           "Unsafe dynamic attribute reflection or IFC attribute","Missing or ambiguous original anchor"}
                    diag={"stage":stage,"error_type":type(ex).__name__,
                          "reason":str(ex) if str(ex) in known else "Other validation rejection"}
            need((final is not None)==(r["state"]==w.d.TERMINAL[0]),"Replay disagrees with original admission")
            if final is not None:
                need(digest(final)==rec["final_sha256"],"Final text hash drift")
                accepted[slot]=(env,final)
            rows[slot]={"source_sha256":item.bundle.source_sha,"request_sha256":r["request_sha"],
                "count_request_sha256":r["count_sha"],"count_body_sha256":ca["body_sha"],
                "response_body_sha256":ra["body_sha"],"provider_status":body["status"],
                "receipt":rec,"rejection_diagnostic":diag}
    recs=[r["receipt"] for r in rows.values()]
    total=sum(r["estimated_total_with_count_contingency_micro_usd"] for r in recs)
    need(total<=w.CAP and len({r["response_id_sha256"] for r in recs})==24 and not i.prior_ids&{r["response_id_sha256"] for r in recs},"Accounting mismatch")
    report={"status":"ACTUAL_REMAINING24_COLLECTION_VERIFIED","scope_sha256":SCOPE_SHA,"approval_sha256":APPROVAL_SHA,
        "screen_sha256":w.c.SCREEN_SHA,"publisher_identity_sha256":w.c.RIGHTS_SHA,"order":list(i.order),
        "slots":rows,"actual_count_calls":24,"actual_generation_calls":24,"additional_provider_calls":0,"retries":0,
        "cost":{"rounded_accounted_micro_usd":total,
           "generation_estimate_usd":str(sum(Decimal(r["estimated_generation_cost_usd"]) for r in recs)),
           "count_contingency_usd":str(sum(Decimal(r["count_request_contingency_usd"]) for r in recs)),
           "remaining_reserve_micro_usd":0,"invoice_reconciled":False},
        "generated_python_execution_authorized_by_collection":False,"official_equivalence":False}
    return i,report,accepted

def evaluate(i,collection,accepted):
    need(COLLECTION.is_file() and json.loads(COLLECTION.read_bytes())==collection,"Frozen collection mismatch")
    need(not EVALUATION.exists(),"Existing evaluation, do not replay")
    gt_raw=GT_IDENTITY.read_bytes()
    need(digest(gt_raw)==GT_IDENTITY_SHA,"Reference identity report drift")
    gt_evidence=json.loads(gt_raw)
    need(gt_evidence["continuation_sha256"]==w.CONTINUATION_PIN and len(gt_evidence["rows"])==8 and
         all(x["published_bytes_match"] for x in gt_evidence["rows"]),"Reference publisher identity missing")
    gt_pins={x["task_id"]:x["sha256"] for x in gt_evidence["rows"]}
    need(set(gt_pins)=={s.split("/")[0] for s in i.order},"Reference roster mismatch")

    natives={s for s in accepted if s.endswith("/I_NATIVE")}
    need(natives==set(SCRIPT_SHA),"Explicit reviewed native hash roster required")
    for slot in natives:
        final=accepted[slot][1]
        need(candidate_content_sha256(final)==SCRIPT_SHA[slot]==collection["slots"][slot]["receipt"]["final_sha256"],"Review pin mismatch")
        preflight_generated_python(final)
    if natives:controls.check_worker()
    root=w.local_root()/"remaining24-evaluation-v1";root.mkdir(exist_ok=False)
    records={r["task_id"]:r for r in read_tasks(ROOT/"data/tasks.jsonl")}
    result={}
    for slot in i.order:
        tid,arm=slot.split("/");item,_=i.by_slot[slot];row=collection["slots"][slot]
        folder=root/slot.replace("/","-");folder.mkdir()
        claim={"slot":slot,"collection_sha256":digest(COLLECTION.read_bytes()),
               "source_sha256":item.bundle.source_sha,"response_body_sha256":row["response_body_sha256"],
               "final_sha256":row["receipt"].get("final_sha256"),"candidate_repair":False}
        write(folder/"claim.json",claim)
        if slot not in accepted:
            outcome={"status":"SUBMISSION_REJECTED","strict_itt":False,"itt_score":0.0,"native_score":None,
                "compiled":False,"generated_python_executed":False,"rejection":row["rejection_diagnostic"]}
        else:
            env,final=accepted[slot];dest=folder/"result.ifc";executed=False;stage="ADMISSION"
            try:
                need(digest(item.source.read_bytes())==item.bundle.source_sha,"Source drift")
                if arm=="I_NATIVE":
                    need(digest(final)==SCRIPT_SHA[slot],"Script drift")
                    inp=folder/"input";inp.mkdir();f=inp/"input.ifc";f.write_bytes(item.source.read_bytes())
                    taskdir=folder/"task";taskdir.mkdir();script=taskdir/"solution.py";script.write_bytes(final)
                    stage="ISOLATED_PYTHON"
                    raw=controls.worker.isolated_run(["/opt/ifc_worker/run_candidate.py"],
                        {"/input":inp,"/task":taskdir},candidate=True,wall_seconds=15)
                    executed=True
                    output=_recover_ifc(raw)
                    need(digest(f.read_bytes())==item.bundle.source_sha and digest(script.read_bytes())==SCRIPT_SHA[slot],"Mount drift")
                    with dest.open("xb") as h:h.write(output)
                else:
                    doc=a.FactorialDocument(arm,item.source,source_sha=item.bundle.source_sha,transport="exact")
                    need(doc.base==item.bundle.base(arm) and doc.submit(env).final_bytes==final,"Submission drift")
                    stage="XML_COMPILE";doc.compile_accepted(dest)
                output_sha=digest(dest.read_bytes());stage="GRADING"
                # Load grader-only target data after writing the frozen candidate.
                task=records[tid]
                gt=ROOT/"data/ifc"/repo_asset_path(task["ground_truth_ifc"])
                gtsha=digest(gt.read_bytes())
                need(gtsha==gt_pins[tid],"Reference IFC publisher pin mismatch")
                from src.evaluation.bim_edit_scorer import score_ifc_result,GraderTask
                g=score_ifc_result(source_ifc=item.source,ground_truth_ifc=gt,result_ifc=dest,
                    task=GraderTask(tid,task["operation"],task["target"]["entity_type"],tuple(task["target"]["guids"])))
                need(digest(dest.read_bytes())==output_sha and digest(gt.read_bytes())==gtsha,"Grading artifact drift")
                measured=g["status"]=="INDEPENDENT_IFC_SCORED"
                invalid=g["status"]=="INVALID_OUTPUT_IFC"
                outcome={"status":g["status"],"strict_itt":bool(g["strict_pass"]) if measured else False if invalid else None,
                    "itt_score":g["final_score"] if measured else 0.0 if invalid else None,
                    "compiled":True,"result_ifc_sha256":output_sha,"generated_python_executed":executed,
                    "native_score":{k:g.get(k) for k in ("geometry","semantics","topology","final_score","strict_pass","failure_codes","metric_origin","ground_truth_ifc_sha256")}}
            except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError) as ex:
                known=stage=="XML_COMPILE" and isinstance(ex,(ValueError,RuntimeError)) and not any(
                    t in str(ex).lower() for t in ("deadline","timeout","source drift","source changed","source sha","result path","already consumed"))
                outcome={"status":"XML_COMPILER_REJECTED" if known else "UNRESOLVED",
                    "strict_itt":False if known else None,"itt_score":0.0 if known else None,
                    "compiled":dest.exists(),"generated_python_executed":executed,
                    "native_score":None,"stage":stage,"error_type":type(ex).__name__}
            need(digest(item.source.read_bytes())==item.bundle.source_sha,"Original changed")
        result[slot]={"claim":claim,"result":outcome,"usage":row["receipt"]["usage"]}
        write(folder/"result.json",result[slot])
        print("EVAL",slot,json.dumps(outcome,sort_keys=True),flush=True)
    report={"status":"ACTUAL_REMAINING24_EXTERNAL_EVALUATION","collection_sha256":digest(COLLECTION.read_bytes()),
        "scope_sha256":SCOPE_SHA,"reference_identity_sha256":GT_IDENTITY_SHA,"results":result,"order":list(i.order),
        "actual_generation_calls":24,"additional_provider_calls":0,"candidate_repair":False,"retries":0,
        "reviewed_native_script_sha256":SCRIPT_SHA,"metric_origin":"independent-reimplementation","official_equivalence":False,
        "passed":sum(x["result"]["strict_itt"] is True for x in result.values()),
        "failed":sum(x["result"]["strict_itt"] is False for x in result.values()),
        "unresolved":sum(x["result"]["strict_itt"] is None for x in result.values()),
        "limitations":["eight remaining original tasks, capacity-defined subset, not a representative sample",
            "metadata-masked common observations","rejected submissions counted zero ITT, no native score",
            "trusted host XML compiler vs isolated Python worker","official executable not reproduced"]}
    write(root/"evaluation.json",report)
    print("EVALUATION_SHA256",write(EVALUATION,report),flush=True)

def main():
    p=argparse.ArgumentParser();p.add_argument("--write-collection",action="store_true")
    p.add_argument("--review-native",action="store_true");p.add_argument("--evaluate",action="store_true")
    args=p.parse_args();i,report,accepted=audit()
    if args.write_collection:
        print("COLLECTION_SHA256",write(COLLECTION,report),flush=True)
    for slot,r in report["slots"].items():
        rec=r["receipt"];print("RECEIPT",slot,rec["status"],rec["usage"],r["rejection_diagnostic"],flush=True)
    print("COST",report["cost"],flush=True)
    if args.review_native:
        for slot,(_,final) in accepted.items():
            if not slot.endswith("/I_NATIVE"):continue
            tree=ast.parse(final)
            print("NATIVE_REVIEW",slot,digest(final),len(final),json.dumps({
                "imports":[ast.unparse(n) for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom))],
                "calls":sorted(set(ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call))),
                "paths":[n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and "/" in n.value]
            },ensure_ascii=True),flush=True)
    if args.evaluate:evaluate(i,report,accepted)

if __name__=="__main__":main()
