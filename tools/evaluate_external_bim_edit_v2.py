"""Read-only receipt audit and trusted XML-only evaluation of V2 development retest.
No provider calls, generated Python execution, repair, or historical scoring changes.
"""
import argparse,ast,json,os,sqlite3
from collections import Counter
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from tools import external_bim_edit_v2_live as w
from tools import diagnose_external_bim_edit_11 as old
from src.data.bim_edit import read_tasks,repo_asset_path
from src.evaluation.bim_edit_scorer import GraderTask
from src.runner.one_shot_text_transport import need,digest

ROOT=w.v.ROOT
APPROVAL_SHA="263fecf4144f3e786f89ff314b7476d2aa292d3eb53d2053dd9028a7f0461726"
COLLECTION=ROOT/"reports/external_bim_edit_v2_actual_collection.json"
XML_REPORT=ROOT/"reports/external_bim_edit_v2_actual_xml_evaluation.json"

def write(path,obj):
    raw=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb") as h:h.write(raw);h.flush();os.fsync(h.fileno())
    return digest(raw)

def audit(i=None):
    if i is None:i=w.Inputs()
    i.verify();old.verify_pins()
    root=w.local_root();ap=root/"approval.json";db=root/"collection.sqlite3";marker=root/"run-claimed.json"
    for path in (ap,db,marker):need(path.is_file() and w.live._ordinary(path),"Missing/unsafe V2 artifact")
    raw=ap.read_bytes();need(digest(raw)==APPROVAL_SHA,"V2 approval drift")
    auth=w.c.crud.loads(raw)
    need(auth["protocol_id"]==w.v.PROTOCOL and auth["manifest_sha256"]==w.PIN and auth["historical_result_sha256"]==w.v.HISTORICAL_SHA and
        auth["publisher_identity_sha256"]==w.c.RIGHTS_SHA and auth["approved_scope"]==w.SCOPE and
        auth["max_token_cost_usd"]=="2.30" and auth["authorize_collection"] is True and
        auth["authorize_masked_public_observation_transfer"] is True and auth["authorize_candidate_execution"] is False,"V2 approval scope drift")
    need(marker.read_bytes()==w.d.render({"mode":w.MODE,"manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA}).encode(),"V2 claim drift")
    l=object.__new__(w.Ledger);l.inputs=i;l.order=i.order;l.requests=i.requests;l.approval_sha=APPROVAL_SHA
    l._receipt_cache={};l.policy=l._policy_body()
    rows={};accepted={};states={};counts=0;responses=0
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as conn:
        conn.row_factory=sqlite3.Row;conn.execute("PRAGMA query_only=ON");conn.execute("BEGIN")
        slots=l._validate(conn)
        need(len(slots)==33,"V2 roster mismatch")
        for r in slots:
            slot=r["arm"];states[slot]=r["state"]
            if r["state"] not in w.d.TERMINAL:continue
            need(r["held_micro"]==0 and r["claim_sha"] is None,"Unsettled terminal receipt")
            item,arm=i.by_slot[slot];rec=json.loads(r["receipt"])
            ca=conn.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
            ra=conn.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
            body=w.c.crud.loads(ra["body"])
            final=None;env=None;diag=None
            if body["status"]=="completed":
                try:
                    msgs=[x for x in body["output"] if x["type"]=="message"]
                    need(len(msgs)==1 and len(msgs[0]["content"])==1 and msgs[0]["content"][0]["type"]=="output_text","Expected one text item")
                    env=msgs[0]["content"][0]["text"].encode("utf8")
                    if "submission_sha256" in rec:need(digest(env)==rec["submission_sha256"],"Submission hash mismatch")
                    sess,a=w.v.admit(item,arm,env)
                    final=a.final_bytes
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,UnicodeError,RecursionError) as ex:
                    diag=old.safe_reason(ex)
            need((final is not None)==(r["state"]==w.d.TERMINAL[0]),"V2 replay admission drift")
            if final is not None:
                need(digest(final)==rec["final_sha256"],"Accepted final hash drift")
                accepted[slot]=(env,final)
            rows[slot]={"source_sha256":item.bundle.source_sha,"request_sha256":r["request_sha"],
                "count_request_sha256":r["count_sha"],"count_body_sha256":ca["body_sha"],
                "response_body_sha256":ra["body_sha"],"provider_status":body["status"],
                "receipt":rec,"rejection_diagnostic":diag}
        counts=conn.execute("SELECT COUNT(*) FROM count_artifacts").fetchone()[0]
        responses=conn.execute("SELECT COUNT(*) FROM response_artifacts").fetchone()[0]
        held=sum(r["held_micro"] for r in slots)
        accounted=sum(r["accounted_micro"] for r in slots)
    recs=[r["receipt"] for r in rows.values()]
    total=sum(r["estimated_total_with_count_contingency_micro_usd"] for r in recs)
    need(total==accounted and total+held<=w.CAP and len({r["response_id_sha256"] for r in recs})==len(rows)
        and not i.prior_ids&{r["response_id_sha256"] for r in recs},"Receipt accounting drift")
    report={"status":"V2_COLLECTION_TERMINAL_VERIFIED" if len(rows)==33 else "V2_PARTIAL_COLLECTION_VERIFIED",
        "manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA,"historical_result_sha256":w.v.HISTORICAL_SHA,
        "order":list(i.order),"states":states,"slots":rows,"count_artifacts":counts,"response_artifacts":responses,
        "terminal_slots":len(rows),"additional_provider_calls_by_audit":0,"native_execution_authorized":False,
        "cost":{"rounded_accounted_micro_usd":total,"generation_estimate_usd":str(sum(Decimal(r["estimated_generation_cost_usd"]) for r in recs)),
            "count_contingency_usd":str(sum(Decimal(r["count_request_contingency_usd"]) for r in recs)),
            "held_micro_usd":held,"invoice_reconciled":False},"official_equivalence":False,"heldout":False}
    return i,report,accepted

def reference_pins():
    old.verify_pins()
    pins={}
    for slot,row in json.loads(w.first.EVALUATION.read_bytes())["results"].items():
        native=row["result"].get("native_score") or {}
        pin=native.get("ground_truth_ifc_sha256")
        if pin:
            tid=slot.split("/")[0];need(tid not in pins or pins[tid]==pin,"Historical reference ambiguity")
            pins[tid]=pin
    raw=w.remaining.GT_IDENTITY.read_bytes();need(digest(raw)==w.remaining.GT_IDENTITY_SHA,"Reference identity drift")
    for r in json.loads(raw)["rows"]:
        need(r["published_bytes_match"] and r["task_id"] not in pins,"Historical reference mismatch")
        pins[r["task_id"]]=r["sha256"]
    need(len(pins)==11,"Missing original reference pins")
    return pins

def evaluate_xml(i,collection,accepted):
    need(collection["terminal_slots"]==33 and COLLECTION.is_file() and json.loads(COLLECTION.read_bytes())==collection,"Complete frozen collection required")
    need(not XML_REPORT.exists(),"Existing XML evaluation; no replay")
    root=w.local_root()/"v2-xml-evaluation";root.mkdir(exist_ok=True)
    need(w.live._ordinary(root),"Unsafe XML evaluation root")
    collection_sha=digest(COLLECTION.read_bytes())
    pins=reference_pins()
    records={r["task_id"]:r for r in read_tasks(ROOT/"data/tasks.jsonl")}
    results={}
    for slot in i.order:
        tid,arm=slot.split("/");item,_=i.by_slot[slot];row=collection["slots"][slot]
        # All slots preserved, including accepted but unexecuted Python.
        if slot not in accepted:
            results[slot]={"status":"SUBMISSION_REJECTED_OR_INCOMPLETE","strict_itt":False,"itt_score":0.0,
                "native_score":None,"compiled":False,"rejection":row["rejection_diagnostic"]}
        elif arm=="I_NATIVE":
            results[slot]={"status":"NATIVE_REVIEW_AND_EXECUTION_PENDING","strict_itt":None,"itt_score":None,
                "native_score":None,"compiled":False,"final_sha256":digest(accepted[slot][1])}
        else:
            folder=root/slot.replace("/","-");claim={"slot":slot,"collection_sha256":collection_sha,
                "source_sha256":item.bundle.source_sha,"response_body_sha256":row["response_body_sha256"],
                "final_sha256":row["receipt"]["final_sha256"],"candidate_repair":False}
            if folder.exists():
                need(w.live._ordinary(folder) and (folder/"claim.json").is_file() and
                    json.loads((folder/"claim.json").read_bytes())==claim,"Existing attempt claim mismatch")
                need((folder/"outcome.json").is_file(),"Unresolved interrupted XML attempt; no replay")
                outcome=json.loads((folder/"outcome.json").read_bytes())
                if outcome.get("result_ifc_sha256"):need(digest((folder/"result.ifc").read_bytes())==outcome["result_ifc_sha256"],"Sealed output drift")
            else:
                folder.mkdir();write(folder/"claim.json",claim);dest=folder/"result.ifc"
                stage="ADMISSION"
                try:
                    env,final=accepted[slot];sess,a=w.v.admit(item,arm,env)
                    need(a.final_bytes==final and a.final_sha256==claim["final_sha256"],"Accepted text drift")
                    stage="XML_COMPILE";compiled=sess.compile_accepted(dest)
                    output_sha=compiled["result_sha256"];stage="GRADING"
                    task=records[tid];gt=ROOT/"data/ifc"/repo_asset_path(task["ground_truth_ifc"])
                    g=w.v.score_sealed(source=item.source,source_sha=item.bundle.source_sha,reference=gt,reference_sha=pins[tid],
                        result=dest,result_sha=output_sha,task=GraderTask(tid,task["operation"],task["target"]["entity_type"],tuple(task["target"]["guids"])))
                    measured=g["status"]=="INDEPENDENT_IFC_SCORED";invalid=g["status"]=="INVALID_OUTPUT_IFC"
                    outcome={"status":g["status"],"strict_itt":bool(g["strict_pass"]) if measured else False if invalid else None,
                        "itt_score":g["final_score"] if measured else 0.0 if invalid else None,"compiled":True,
                        "route":compiled["route"],"result_ifc_sha256":output_sha,"result_bytes":compiled["result_bytes"],
                        "native_score":{k:g.get(k) for k in ("geometry","semantics","topology","final_score","strict_pass","failure_codes","metric_origin","ground_truth_ifc_sha256")}}
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError,RecursionError) as ex:
                    known=stage=="XML_COMPILE" and isinstance(ex,ValueError) and not any(t in str(ex).lower() for t in
                        ("deadline","timeout","source drift","source changed","source sha","result path","already consumed","fresh result"))
                    outcome={"status":"XML_COMPILER_REJECTED" if known else "UNRESOLVED",
                        "strict_itt":False if known else None,"itt_score":0.0 if known else None,
                        "compiled":dest.exists(),"native_score":None,"stage":stage,"diagnostic":old.safe_reason(ex)}
                    if dest.is_file():outcome["result_ifc_sha256"]=digest(dest.read_bytes())
                    write(folder/"private_error.json",{"error_type":type(ex).__name__,"message":str(ex)})
                need(digest(item.source.read_bytes())==item.bundle.source_sha,"Original source drift")
                write(folder/"outcome.json",outcome)
            results[slot]=outcome
        print("V2_EVAL",slot,results[slot]["status"],results[slot]["itt_score"],flush=True)
    report={"status":"V2_XML_EVALUATION_NATIVE_EXECUTION_PENDING","manifest_sha256":w.PIN,"collection_sha256":collection_sha,
        "results":results,"by_arm":{arm:{"total":11,"pass":sum(r["strict_itt"] is True for s,r in results.items() if s.endswith("/"+arm)),
            "fail":sum(r["strict_itt"] is False for s,r in results.items() if s.endswith("/"+arm)),
            "unresolved":sum(r["strict_itt"] is None for s,r in results.items() if s.endswith("/"+arm)),
            "scored":sum(r["native_score"] is not None and r["itt_score"] is not None for s,r in results.items() if s.endswith("/"+arm))}
            for arm in w.c.s.ORDER},"candidate_repair":False,"generated_python_executed":False,"additional_provider_calls":0,
        "official_equivalence":False,"heldout":False}
    write(XML_REPORT,report)
    return report

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--write-collection",action="store_true")
    ap.add_argument("--evaluate-xml",action="store_true");ap.add_argument("--review-native",action="store_true")
    a=ap.parse_args();i,r,accepted=audit()
    print("SUMMARY",json.dumps({k:v for k,v in r.items() if k not in ("slots","states","order")},sort_keys=True),flush=True)
    print("STATES",dict(Counter(r["states"].values())),flush=True)
    if a.write_collection:
        need(r["terminal_slots"]==33,"No partial overwrite of final report")
        print("COLLECTION_SHA",write(COLLECTION,r),flush=True)
    if a.review_native:
        for slot,(_,final) in accepted.items():
            if slot.endswith("/I_NATIVE"):
                tree=ast.parse(final)
                print("NATIVE_REVIEW",slot,digest(final),len(final),json.dumps({
                    "imports":[ast.unparse(n) for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom))],
                    "calls":sorted({ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call)})},ensure_ascii=True),flush=True)
    if a.evaluate_xml:
        q=evaluate_xml(i,r,accepted);print("XML_REPORT_SHA",digest(XML_REPORT.read_bytes()),"BY_ARM",q["by_arm"],flush=True)
if __name__=="__main__":main()
