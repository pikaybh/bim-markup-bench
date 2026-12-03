"""Read-only audit and exact-receipt evaluation of actual 144-slot OWN factorial.
No provider calls, no repairs, no arbitrary generated-code admission.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal
import argparse,json,sqlite3,os
from tools import reference_transport_live as w
from tools import reference_transport_admission as admission
from tools import reference_transport_factorial as factorial
from tools import creation_guidance_isolated_controls as controls
from src.runner.one_shot_text_transport import need,digest,apply_text_submission
from src.imperative_control.tool_policy import preflight_generated_python
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument
from src.runner.generated_candidate import _recover_ifc,candidate_content_sha256

APPROVAL_SHA="955a7b9ba3b2127803f070da423154a96ce8a2c205a8df9ac2481faa79ee3a6a"
COLLECTION=w.ROOT/"reports/g3_reference_transport_actual_collection_20261201.json"
EVALUATION=w.ROOT/"reports/g3_reference_transport_actual_evaluation_20261201.json"
DIR="evaluation-actual-reference-transport-v1"
# Reviewed exact text from the actual immutable receipts; no semantic edits.
SCRIPT_SHA={
  "OWN-REF-TRANS-001/current/exact/I_NATIVE": "eaf5afe44a4d1545f2efc0a905a57933f89ff60ae4694b12145d6bb34633bef2",
  "OWN-REF-TRANS-001/legacy/line/I_NATIVE": "01f8e8771e1a6f0ac72b32583c2c9f67fdf7d5e924bd56a5a9d357943e538a5e",
  "OWN-REF-TRANS-001/current/line/I_NATIVE": "f7ecd42300daece9c8a1922f865cfd54622e59bb39c71659904c1993d32bba1e",
  "OWN-REF-TRANS-001/legacy/exact/I_NATIVE": "2ec42b694728ea0a7d628e3e8f98bdae5736ec9b08c5b5ec94f4bff96f3b5386",
  "OWN-REF-TRANS-002/legacy/line/I_NATIVE": "919142e50cf592ba20ae2635ac53b15990dda819a115f1493c96466fbd47ada8",
  "OWN-REF-TRANS-002/current/exact/I_NATIVE": "b1ea9b86afbe2d18767200462795f484eb76bf7d18de6727485d430b20707f85",
  "OWN-REF-TRANS-002/legacy/exact/I_NATIVE": "d45c9d220ea1e773f549f34fe0dafa3b9c66be143bcb627ef15be6d26eaa13d4",
  "OWN-REF-TRANS-002/current/line/I_NATIVE": "355f419fc69f6077817b50acf22d53d3fafd6ea96627296f519f449aa7c740f2",
  "OWN-REF-TRANS-003/legacy/line/I_NATIVE": "46759ca349894988fac475ef62c56419679315dd9fb89bebcce47132be38495a",
  "OWN-REF-TRANS-003/current/exact/I_NATIVE": "e9f9a7fd413b894cff640910840d0e2727bc59c2a07a9804faecf92b0f6672fc",
  "OWN-REF-TRANS-003/legacy/exact/I_NATIVE": "847e82ce0a2f6adccdcafc70941005eb97a05527a456800aa8b8539a389d85df",
  "OWN-REF-TRANS-003/current/line/I_NATIVE": "44f1f1d40a318802b1a17abccac7cd3dc90ec6f64f5c4c947530aa62eccf89bc",
  "OWN-REF-TRANS-004/legacy/exact/I_NATIVE": "e7ad4cfd08b37fe2a0edbd29f2cdfdc55eee7b9a3bdc7ba5c2db1198a6dce122",
  "OWN-REF-TRANS-004/current/exact/I_NATIVE": "691941879329feacfbf99747f5bb9fb4d8ec8554f33dff66c2d92d1326b67727",
  "OWN-REF-TRANS-004/current/line/I_NATIVE": "f77d9699858823771e59adf279230680ca399224a4d08aabeba9d870bf8c9f57",
  "OWN-REF-TRANS-005/legacy/exact/I_NATIVE": "ac0da36326b0cd70f687230e356160f2250a0f5276da21a4ef2d0dd1a3bfc5c1",
  "OWN-REF-TRANS-005/legacy/line/I_NATIVE": "39781544f6e989635e28076f7ab6fe5954e81e90bf07b7237f02f48cf5441bff",
  "OWN-REF-TRANS-005/current/line/I_NATIVE": "1e5315549f3fa470fcc8b3e4a67496f763c8b9b42fb172b4f29384c2355a522b",
  "OWN-REF-TRANS-005/current/exact/I_NATIVE": "7ee3a2e40bfb2dac9a7ebc83c5386c0fadc513815e7c3ac2f07d95bcacc4fa60",
  "OWN-REF-TRANS-006/legacy/exact/I_NATIVE": "fa478f197cb83a2035fad84a977d2d244a06f1eaa8ae065b1e110f2fef34e7d5",
  "OWN-REF-TRANS-006/legacy/line/I_NATIVE": "453123fbbb5ff42db3ecc33f535e5fc06b5b99311c3f1bfb0a8ca6f7822d4c20",
  "OWN-REF-TRANS-006/current/line/I_NATIVE": "e55ab0c2f64bf128a27eebc3c751733e5eb1446f26a51e194dd3caf4cfc4c3a2",
  "OWN-REF-TRANS-006/current/exact/I_NATIVE": "227935e33e3588add7196af5801450e1277eaf8d969ae27bed32f57da2001b92",
  "OWN-REF-TRANS-007/current/line/I_NATIVE": "59756babb719c42e3e5962c4f572d0683b84231bc51087ea0f1f0508bd3cbbfe",
  "OWN-REF-TRANS-007/legacy/line/I_NATIVE": "9928cf6e59c35eb5d4f0abe925e04487ec3608a00cb069352bdb18ac5b161eaa",
  "OWN-REF-TRANS-007/current/exact/I_NATIVE": "04161b320187a703e954cecbeff92e90948620db7172b2cd4375803be7634feb",
  "OWN-REF-TRANS-008/current/line/I_NATIVE": "122d98c91441281d4ee2a25475731841df3eb14141ee4fedac28196480853a60",
  "OWN-REF-TRANS-008/legacy/exact/I_NATIVE": "fcd1461afe9b8fe79a5b5543b6b76dc79ff568ed39bb539ab3f2cc9e8b648b83",
  "OWN-REF-TRANS-008/current/exact/I_NATIVE": "549ac67090cb8027dbf05fbd5bc56018c25cbee5026ea4ba8f39864f5d17a400",
  "OWN-REF-TRANS-008/legacy/line/I_NATIVE": "d3c7917167255b126e5e4cfd1d0a050566b881c221c04d61ecd30706ac418fd0",
  "OWN-REF-TRANS-009/current/line/I_NATIVE": "6bc1d5ec9b35beb6d5032cd4762a2e081721b5b74f2d54bb58574a620caf7220",
  "OWN-REF-TRANS-009/current/exact/I_NATIVE": "32e3c04486d6fb42a12b9a9d9d64b37d8560156acc94a3f5c83d3dc9ea60181d",
  "OWN-REF-TRANS-009/legacy/line/I_NATIVE": "ca6435d2974a70168b381a55e2f75da5ea309a54e1c029796d56e669dd45cce4",
  "OWN-REF-TRANS-010/current/line/I_NATIVE": "c3375e6da99b65a7627d7835f3265bdd272fed7f79b7112927b3e3384fe6b92a",
  "OWN-REF-TRANS-010/current/exact/I_NATIVE": "c131e25b27a4c155275d3d0c7b6f12c8e5ca2af88c8edb0dcfc60786fab49d90",
  "OWN-REF-TRANS-010/legacy/exact/I_NATIVE": "adcb1a98eb4e9366346cff25fe64439318e0aae464530f00d07d625550486c35",
  "OWN-REF-TRANS-010/legacy/line/I_NATIVE": "c7eade466eba46bc72a3ec2e9a1a5081bde4c07a41a67d97d814a92ae705c9e7",
  "OWN-REF-TRANS-011/current/exact/I_NATIVE": "0c25d71d1b7ae7113230862cbd8e6d7a8d2fe58d0dc6d72868e05b428425de1d",
  "OWN-REF-TRANS-011/current/line/I_NATIVE": "a5c8e65b5dbc38d73754d8cb0ed92e51d7bf28f516e5398111fa4b66462b61c6",
  "OWN-REF-TRANS-011/legacy/line/I_NATIVE": "72946a6843b097bf96ca9d469436ca1d6fe090ce2295f987faa4c9b57e741ea9",
  "OWN-REF-TRANS-012/current/exact/I_NATIVE": "b67cc0911f8f51d5f82a93162744fe438bc8a30d4b138896405a3e09465d971e",
  "OWN-REF-TRANS-012/current/line/I_NATIVE": "a7009c769b98a02673b48b6c64049cb02012044c066ad1c948c7eea5e5c08d89",
  "OWN-REF-TRANS-012/legacy/line/I_NATIVE": "1add2309935d8a7988cdfdce5606b4b12f5718f22421896eb0e62e102caa8bec",
  "OWN-REF-TRANS-012/legacy/exact/I_NATIVE": "a3ddbc75d58e19ed1c46644d03df2b2ac80fb42bbb7efe2ce70072684a0b88a4"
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
    l._receipt_cache={};l.inputs=i;l.order=i.order;l.requests=i.requests;l.approval_sha=APPROVAL_SHA;l.policy=l._policy_body()
    need((root/"run-claimed.json").read_bytes()==w.d.render({"mode":w.MODE,"manifest_sha256":w.PIN,
        "approval_sha256":APPROVAL_SHA}).encode(),"Run claim mismatch")
    rows={};submissions={}
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row;c.execute("PRAGMA query_only=ON");c.execute("BEGIN")
        slots=l._validate(c)
        need(len(slots)==144 and all(r["state"] in w.d.TERMINAL and r["held_micro"]==0 and r["claim_sha"] is None for r in slots),"Incomplete collection")
        for tab in ("count_artifacts","response_artifacts"):
            need(c.execute("SELECT COUNT(*) FROM "+tab).fetchone()[0]==144,"Receipt inventory mismatch")
        for r in slots:
            slot=r["arm"];task,reference,transport,arm=slot.split("/")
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
                    candidate=(apply_text_submission(arm,i.bundles[slot].base(arm),env) if transport=="line" else admission.exact.apply(arm,i.bundles[slot].base(arm),env,expected_base_sha=digest(i.bundles[slot].base(arm))))
                    stage="PYTHON_PREFLIGHT" if arm=="I_NATIVE" else "XML_SUBMISSION_VALIDATION"
                    if arm=="I_NATIVE":preflight_generated_python(candidate)
                    else:
                        doc=admission.FactorialDocument(arm,i.sources[slot],source_sha=i.bundles[slot].source_sha,transport=transport)
                        need(doc.base==i.bundles[slot].base(arm),"Base drift")
                        need(doc.submit(env).final_bytes==candidate,"Accepted bytes mismatch")
                    final=candidate
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,UnicodeError) as e:
                    diagnostic={"stage":stage,"error_type":type(e).__name__,"reason":str(e)[:240]}
            need((final is not None)==(r["state"]==w.d.TERMINAL[0]),"Submission replay disagrees with original receipt")
            if env is not None and "submission_sha256" in rec:need(digest(env)==rec["submission_sha256"],"Envelope drift")
            if final is not None:need(digest(final)==rec["final_sha256"],"Final text drift")
            rows[slot]={"task_id":task,"reference":reference,"transport":transport,"arm":arm,"source_sha256":i.entries[slot]["source_sha256"],
                "generation_request_sha256":r["request_sha"],"count_request_sha256":r["count_sha"],
                "count_body_sha256":ca["body_sha"],"generation_body_sha256":ra["body_sha"],
                "provider_status":body["status"],"provider_model":body["model"],
                "provider_created_at_unix":body.get("created_at"),"receipt":rec,"rejection_diagnostic":diagnostic}
            submissions[slot]=(env,final)
    by={}
    for ref in ("legacy","current"):
        for t in ("line","exact"):
            for a in ("D_FULL","D_MANAGED","I_NATIVE"):
                rr=[r["receipt"] for r in rows.values() if r["reference"]==ref and r["transport"]==t and r["arm"]==a]
                by[ref+"/"+t+"/"+a]={"slots":len(rr),"validated":sum(r["status"]==w.d.TERMINAL[0] for r in rr),
                    **{k:sum(r["usage"][k] for r in rr) for k in ("input_tokens","output_tokens","total_tokens","reasoning_tokens")}}
    recs=[r["receipt"] for r in rows.values()]
    total=sum(r["estimated_total_with_count_contingency_micro_usd"] for r in recs)
    need(total==276964 and len({r["response_id_sha256"] for r in recs})==144,"Final settlement mismatch")
    report={"status":"ACTUAL_144_SLOT_COLLECTION_VERIFIED","manifest_sha256":w.PIN,"approval_sha256":APPROVAL_SHA,
      "model":w.p.MODEL,"order":list(i.order),"slots":rows,"by_condition":by,
      "real_generation_requests":144,"real_count_requests":144,"retries":0,
      "rounded_budget_accounted_micro_usd":total,"approved_token_budget_usd":"1.20",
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
    task,reference,transport,arm=slot.split("/")
    case=next(c for c in factorial.cases() if c["id"]==task)
    entry=next(e for e in json.loads(factorial.MANIFEST.read_bytes())["cases"] if e["task_id"]==task)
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
            doc=admission.FactorialDocument(arm,source,source_sha=entry["source_sha256"],transport=transport)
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
    ap.add_argument("--review-native",action="store_true");ap.add_argument("--evaluate",action="store_true");ap.add_argument("--collection-sha256")
    args=ap.parse_args()
    with TemporaryDirectory(prefix="own-factorial-actual-inputs-") as t:
        i,report,submissions=read_actual(Path(t))
        if args.write_collection:
            need(not args.evaluate,"Separate audit and evaluation")
            print("COLLECTION_SHA256",write(COLLECTION,report),flush=True)
        print(json.dumps(report["by_condition"],sort_keys=True),flush=True)
        if args.review_native:
            import ast
            for slot,(_,final) in submissions.items():
                if slot.endswith("/I_NATIVE") and final is not None:
                    tree=ast.parse(final)
                    print("NATIVE_REVIEW",slot,digest(final),len(final),json.dumps({
                        "imports":[ast.unparse(n) for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom))],
                        "calls":sorted(set(ast.unparse(n.func) for n in ast.walk(tree) if isinstance(n,ast.Call))),
                        "strings":[n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str) and ("/" in n.value or "." in n.value)][:30]
                    },ensure_ascii=True),flush=True)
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
            print(slot,row["status"],row.get("stage",""),row.get("reason",""),flush=True)
        i.verify()
        out={"status":"ACTUAL_144_SLOT_EVALUATED","collection_sha256":args.collection_sha256,
             "manifest_sha256":w.PIN,"model":w.p.MODEL,"slots":144,"candidate_repair":False,
             "additional_provider_calls":0,"official_tasks_scored":0,"shared_isolated_native_grader":True,
             "matched_execution_runtime":False,"results":result,
             "passed":sum(r["result"]["itt_success"] is True for r in result.values()),
             "failed":sum(r["result"]["itt_success"] is False for r in result.values()),
             "unresolved":sum(r["result"]["itt_success"] is None for r in result.values())}
        print("EVALUATION_SHA256",write(EVALUATION,out),flush=True)
        print("SUMMARY",out["passed"],out["failed"],out["unresolved"],flush=True)
    return 0

if __name__=="__main__":raise SystemExit(main())
