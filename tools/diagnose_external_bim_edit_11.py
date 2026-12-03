"""Frozen external cohort failure diagnostics. No LLM calls, GT, rescoring,
repairs, or change to first-attempt results. Diagnostic re-execution is limited
to reviewed exact Python hashes and trusted XML compilation in fresh paths."""
import json,sqlite3,os,re
from pathlib import Path
from contextlib import closing
from collections import Counter
from tempfile import TemporaryDirectory
from unittest.mock import patch
from tools import external_bim_edit_cohort_live as c
from tools import evaluate_external_bim_edit_first3 as f
from tools import evaluate_external_bim_edit_remaining24 as e
from tools import reference_transport_admission as a
from tools import creation_guidance_isolated_controls as controls
from src.runner.one_shot_text_transport import digest,need
from src.runner.generated_candidate import _recover_ifc
from src.imperative_control.tool_policy import preflight_generated_python
from src.direct_markup.document_edit_candidate import canonical_document
from src.runtime import standalone_object_graph as graph
ROOT=c.s.ROOT
REPORT=ROOT/"reports/external_bim_edit_11_failure_diagnostic_20261201.json"
PINS={f.COLLECTION:"00aedd8239e36037cce1f4966983fdf1d65dffc885229e5541a5eac43748706f",
      f.EVALUATION:"0f2cf8addf07aad1fbaa67dab9bb5a1f2930b0b13054b79dd3603ebcd23137c4",
      e.COLLECTION:"757f321519515481346ccbdf2efe95b267605e184e0c2981e8835b777f126bab",
      e.EVALUATION:"9e7440393e2b1e70a0bef1907479c1ad95255142efba30a77022fdac301eb31b",
      ROOT/"reports/external_bim_edit_11_task_actual_20261201.json":"e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9"}
def verify_pins():
    for p,h in PINS.items():need(digest(p.read_bytes())==h,"Frozen report drift")
def write(p,x):
    with p.open("xb") as h:
        h.write((json.dumps(x,sort_keys=True,indent=2)+"\n").encode());h.flush();os.fsync(h.fileno())
def safe_reason(exc):
    # Exact exception class and bounded known phrases, not raw candidate/source content.
    msg=str(exc)
    return {"error_type":type(exc).__name__,"message_sha256":digest(msg.encode()),
            "category":classify(msg)}
def classify(msg):
    low=msg.lower()
    patterns=(
      ("outside small return cap","WORKER_OUTPUT_CAP"),
      ("unapproved native schema finding","STRICT_SCHEMA_VALIDATION"),
      ("missing or ambiguous original anchor","LITERAL_ANCHOR_MISMATCH"),
      ("empty anchor only for empty document","EMPTY_ANCHOR"),
      ("overlapping anchors","OVERLAPPING_ANCHORS"),
      ("anchor includes withheld record","VISIBLE_ANCHOR_MISMATCH"),
      ("wrong filename or stale base","FILENAME_OR_BASE_HASH"),
      ("unsafe dynamic attribute","PYTHON_ATTRIBUTE_POLICY"),
      ("unsafe python identifier","PYTHON_IDENTIFIER_POLICY"),
      ("unapproved python module","PYTHON_IMPORT_POLICY"),
      ("bim object cannot be hidden","OBJECT_SECTION_RULE"),
      ("invalid document xml","XML_SYNTAX"),
      ("unplanned semantic graph change","COMPILER_UNSUPPORTED_DELTA"),
      ("unsupported","UNSUPPORTED_OPERATION_OR_TYPE"),
      ("not supported","UNSUPPORTED_OPERATION_OR_TYPE"),
      ("not allowed","GRAMMAR_OR_POLICY_NOT_ALLOWED"),
      ("unknown","UNKNOWN_REFERENCE_OR_FIELD"),
      ("missing","MISSING_REFERENCE_OR_FIELD"),
      ("unexpected","UNEXPECTED_STRUCTURE_OR_DELTA"),
      ("invalid","INVALID_STRUCTURE_OR_VALUE"),
      ("must","GRAMMAR_OR_COMPILER_CONSTRAINT"),
      ("requires","GRAMMAR_OR_COMPILER_CONSTRAINT"),
      ("forbidden","GRAMMAR_OR_COMPILER_CONSTRAINT"),
      ("not found","MISSING_REFERENCE_OR_FIELD"),
      ("deadline","DEADLINE"),
      ("isolated program failed","ISOLATED_PROGRAM_FAILED"),
      ("wall clock limit","WORKER_TIMEOUT"),
      ("exceeded bounded","WORKER_CAPTURE_CAP"))
    for p,k in patterns:
        if p in low:return k
    return "OTHER"
def raw_slot(db,slot,r):
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as cx:
        cx.row_factory=sqlite3.Row;cx.execute("PRAGMA query_only=ON")
        x=cx.execute("SELECT * FROM slots WHERE arm=?",(slot,)).fetchone()
        ca=cx.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
        ra=cx.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
        need(x["state"]==r["receipt"]["status"] and json.loads(x["receipt"])==r["receipt"] and
            x["request_sha"]==r["request_sha256"] and x["count_sha"]==r["count_request_sha256"] and
            digest(ca["body"])==ca["body_sha"]==r["count_body_sha256"] and
            digest(ra["body"])==ra["body_sha"]==r["response_body_sha256"],"Frozen receipt mismatch")
        body=c.crud.loads(ra["body"])
        msg=[z for z in body["output"] if z["type"]=="message"]
        need(body["status"]=="completed" and len(msg)==1 and len(msg[0]["content"])==1,"Unexpected response")
        env=msg[0]["content"][0]["text"].encode()
        need(digest(env)==r["receipt"]["submission_sha256"],"Submission drift")
        return env
def admit(item,arm,env):
    base=item.bundle.base(arm)
    if arm=="D_FULL":
        obj=c.crud.loads(env);visible=item.views["full.xml"].decode()
        need(all(h["old"] and h["old"] in visible and "WITHHELD metadata" not in h["old"] and "WITHHELD metadata" not in h["new"] for h in obj["edits"]),"Anchor includes withheld record")
    doc=a.native_session("exact") if arm=="I_NATIVE" else a.FactorialDocument(arm,item.source,source_sha=item.bundle.source_sha,transport="exact")
    out=doc.submit(env)
    if arm=="D_FULL":c.s.protected_graph_unchanged(base,out.final_bytes,item.protected_ids)
    return doc,out
def worker_diag(item,final,folder,slot):
    need(e.SCRIPT_SHA[slot]==digest(final),"Review pin mismatch")
    preflight_generated_python(final)
    inp=folder/"input";inp.mkdir();(inp/"input.ifc").write_bytes(item.source.read_bytes())
    task=folder/"task";task.mkdir();(task/"solution.py").write_bytes(final)
    original=controls.worker._limited_attach;captured={}
    def attach(cid,seconds):
        r=original(cid,seconds)
        captured.update(returncode=r.returncode,stderr=r.stderr,stdout_sha256=digest(r.stdout.encode()))
        return r
    error=None;output=None
    try:
        with patch.object(controls.worker,"_limited_attach",side_effect=attach):
            raw=controls.worker.isolated_run(["/opt/ifc_worker/run_candidate.py"],
                     {"/input":inp,"/task":task},candidate=True,wall_seconds=15)
        output=_recover_ifc(raw)
    except (ValueError,RuntimeError,OSError) as ex:error=ex
    need(digest((inp/"input.ifc").read_bytes())==item.bundle.source_sha and
         digest((task/"solution.py").read_bytes())==digest(final),"Diagnostic mount drift")
    stderr=captured.get("stderr","")
    # Private file preserves original bounded stderr; public report contains only
    # fixed classifier, Python exception type, and digest.
    write(folder/"private_worker_trace.json",{"stderr":stderr,"exception":str(error) if error else None,
       "returncode":captured.get("returncode"),"stdout_sha256":captured.get("stdout_sha256")})
    exc_names=re.findall(r"(?m)^([A-Za-z_][A-Za-z0-9_.]*(?:Error|Exception)):",stderr)
    errorname=exc_names[-1] if exc_names else None
    if output is not None:category="DIAGNOSTIC_OUTPUT_RECOVERED"
    elif "OWN trusted fixture IFC outside small return cap" in stderr:category="WORKER_OUTPUT_CAP"
    elif errorname in ("TypeError","AttributeError","ModuleNotFoundError","ImportError"):category="PYTHON_API_OR_SIGNATURE_ERROR"
    elif errorname in ("RuntimeError","ValueError","AssertionError","StopIteration","IndexError","KeyError"):category="PYTHON_RUNTIME_OR_MODEL_ASSUMPTION_ERROR"
    elif captured.get("returncode") is not None and captured["returncode"]!=0:category="ISOLATED_NONZERO_EXIT"
    else:category=classify(str(error))
    return {"category":category,"diagnostic_returncode":captured.get("returncode"),
        "python_exception_type":errorname,"stderr_sha256":digest(stderr.encode()),
        "diagnostic_output_recovered":output is not None,"diagnostic_output_sha256":digest(output) if output else None,
        "error_type":type(error).__name__ if error else None}
def main():
    verify_pins();need(not REPORT.exists(),"Diagnostic already exists")
    i=c.Inputs();root=c.local_root();private=root/"failure-diagnostic-v1";private.mkdir(exist_ok=False)
    controls.check_worker()
    results={};full_sources={}
    for coll,ev,db in ((f.COLLECTION,f.EVALUATION,root/"collection.sqlite3"),
                       (e.COLLECTION,e.EVALUATION,root/"remaining24-v1"/"collection.sqlite3")):
        C=json.loads(coll.read_bytes());E=json.loads(ev.read_bytes())
        for slot in C["order"]:
            r=C["slots"][slot];frozen=E["results"][slot]["result"];item,arm=i.by_slot[slot]
            need(r["request_sha256"]==i.entries[slot]["request_sha256"] and digest(item.source.read_bytes())==r["source_sha256"],"Original request/source drift")
            env=raw_slot(db,slot,r)
            folder=private/slot.replace("/","-");folder.mkdir()
            status=frozen["status"];entry={"frozen_status":status,"frozen_strict_itt":frozen["strict_itt"],"request_sha256":r["request_sha256"],"response_body_sha256":r["response_body_sha256"]}
            if status=="INDEPENDENT_IFC_SCORED":
                entry["category"]="NATIVE_SCORED"
            elif status=="SUBMISSION_REJECTED":
                try:admit(item,arm,env)
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,UnicodeError,RecursionError) as ex:
                    entry.update(safe_reason(ex));write(folder/"private_error.json",{"message":str(ex)})
                else:raise RuntimeError("Original rejection not reproduced")
            elif status=="XML_COMPILER_REJECTED":
                doc,out=admit(item,arm,env)
                need(out.final_sha256==r["receipt"]["final_sha256"],"Final hash drift")
                try:doc.compile_accepted(folder/"diagnostic.ifc")
                except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError) as ex:
                    entry.update(safe_reason(ex));write(folder/"private_error.json",{"message":str(ex)})
                else:entry["category"]="DIAGNOSTIC_COMPILE_RECOVERED"
                if arm=="D_FULL" and item.bundle.source_sha not in full_sources:
                    # Check whether the unmodified native source graph is also rejected
                    # by strict compiler; separate source-only control, no ground truth.
                    try:
                        graph.compile_object_graph(canonical_document(arm,item.bundle.base(arm)),folder/"unchanged_control.ifc")
                        baseline={"status":"UNMODIFIED_GRAPH_COMPILED"}
                    except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError) as ex:
                        baseline={"status":"UNMODIFIED_GRAPH_REJECTED",**safe_reason(ex)}
                        write(folder/"private_baseline_error.json",{"message":str(ex)})
                    full_sources[item.bundle.source_sha]=baseline
                if arm=="D_FULL":entry["unmodified_graph_control"]=full_sources[item.bundle.source_sha]
            elif status=="UNRESOLVED" and arm=="I_NATIVE":
                doc,out=admit(item,arm,env)
                need(out.final_sha256==r["receipt"]["final_sha256"],"Final hash drift")
                entry.update(worker_diag(item,out.final_bytes,folder,slot))
            else:raise RuntimeError("Unexpected frozen status")
            need(digest(item.source.read_bytes())==r["source_sha256"],"Source changed")
            results[slot]=entry
            write(folder/"diagnostic.json",entry)
            print("DIAG",slot,json.dumps({k:v for k,v in entry.items() if k not in ("request_sha256","response_body_sha256","message_sha256","stderr_sha256","diagnostic_output_sha256")},sort_keys=True),flush=True)
    verify_pins()
    report={"status":"FROZEN_33_SLOT_FAILURE_DIAGNOSTICS","frozen_report_sha256":PINS[ROOT/"reports/external_bim_edit_11_task_actual_20261201.json"],
        "slots":results,"category_counts":dict(Counter(v["category"] for v in results.values())),
        "unmodified_full_graph_controls":full_sources,"provider_calls":0,"candidate_repair":False,
        "first_attempt_scores_changed":False,"diagnostic_native_runs":4,"diagnostic_scoring":False,
        "limitations":["diagnostic reproductions are separate from frozen first-attempt outcomes","compiler error categories do not establish model vs engine causality without source-only control","worker stderr private and bounded"]}
    write(private/"report.json",report);write(REPORT,report)
    print("REPORT_SHA256",digest(REPORT.read_bytes()),flush=True)
    print("COUNTS",json.dumps(report["category_counts"],sort_keys=True),flush=True)
if __name__=="__main__":main()
