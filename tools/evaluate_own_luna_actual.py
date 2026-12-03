"""Offline evaluation of the three immutable actual OWN Luna responses.

Owner requested evaluation after collection (2026-11-30). This is a
one-run, exact-hash reviewed exception for one benign Python submission,
not a general generated-code execution gate. No SDK client, model calls,
approval renewal, or source/response edits.
"""
from __future__ import annotations
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import monotonic

from src.runner import own_common_runner as own
from src.runner import own_pilot_live_collection as live
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_pilot_durable_transport as d
from src.runner.one_shot_text_transport import need,digest,apply_text_submission
from src.imperative_control.tool_policy import preflight_generated_python

COLLECTION_REPORT=own.ROOT/"reports/g3_own_pilot_luna_actual_collection_20261130.json"
COLLECTION_SHA="f843ff5390c1f043b88c35c2d24a97decd8c943c3fb0bfc4c586cb3114f65279"
REVIEWED_SCRIPT_SHA="a900668c082cc8ec3c3ff461ec443987ec4e976c743bc7494c8194b76607c66e"
EVAL_DIR="evaluation-actual-luna-v1"


def inputs(db):
    """Read-only custody recheck; no live collection ledger or credentials."""
    raw=COLLECTION_REPORT.read_bytes()
    need(digest(raw)==COLLECTION_SHA,"Collection report drift")
    report=json.loads(raw)
    bundle=own.prepare()
    d.frozen_requests(bundle)
    need(report["source_sha256"]==bundle.source_sha and report["manifest_sha256"]==d.MANIFEST_SHA
         and report["model"]==p.MODEL and report["order"]==list(p.ORDER)
         and report["real_generation_requests"]==3 and report["retries"]==0,
         "Wrong collection scope")
    rows={}
    with closing(sqlite3.connect(Path(db).as_uri()+"?mode=ro",uri=True)) as c:
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA query_only=ON")
        slots=c.execute("SELECT * FROM slots ORDER BY ordinal").fetchall()
        need(tuple(s["arm"] for s in slots)==p.ORDER,"Collection roster drift")
        need(c.execute("SELECT COUNT(*) FROM evaluation_artifacts").fetchone()[0]==0,
             "Unexpected evaluation in collection ledger")
        for s in slots:
            a=s["arm"]; expected=report["arms"][a]
            art=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(a,)).fetchone()
            count=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(a,)).fetchone()
            need(art is not None and count is not None and s["state"]==d.TERMINAL[0]
                 and digest(art["body"])==art["body_sha"]==expected["generation_body_sha256"]
                 and art["request_sha"]==s["request_sha"]==expected["generation_request_sha256"]
                 and digest(count["body"])==count["body_sha"]==expected["count_body_sha256"]
                 and count["request_sha"]==s["count_sha"]==expected["count_request_sha256"]
                 and json.loads(count["body"])["input_tokens"]==s["count"],
                 "Stored response/count identity mismatch")
            rec=live.priced_receipt(bundle,a,s["count"],art["body"])
            need(rec==json.loads(s["receipt"])==expected["receipt"]
                 and rec["response_id_sha256"]==s["response_sha"],"Receipt drift")
            response=json.loads(art["body"])
            msg=next(x for x in response["output"] if x["type"]=="message")
            envelope=msg["content"][0]["text"].encode("utf8","strict")
            final=apply_text_submission(a,bundle.base(a),envelope)
            need(digest(envelope)==rec["submission_sha256"] and digest(final)==rec["final_sha256"],
                 "Submission or final text changed")
            rows[a]=(envelope,final,rec)
    need(digest(rows["I_NATIVE"][1])==REVIEWED_SCRIPT_SHA,"Python review hash mismatch")
    return bundle,rows


def native(final,folder):
    need(digest(final)==REVIEWED_SCRIPT_SHA,"Only exact reviewed real submission")
    preflight_generated_python(final)
    host=own.verify_local_own_worker(own.IMAGE_ID)
    need(host.status=="READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON",
         "Pinned OWN worker unavailable")
    started=monotonic()
    dest=folder/"I_NATIVE.ifc"
    # Narrow manual review of this exact immutable script: ifcopenshell only,
    # public source and output paths, wall GUID/name/representation/depth
    # checks and one Depth edit. Existing isolated OWN worker is unchanged.
    result=own.run_offline_own_generated_candidate(own.IMAGE_ID,final,REVIEWED_SCRIPT_SHA,
                    wall_seconds=15,seed=247,export_verified_own_ifc=dest)
    need(result["status"]=="OWN_SYNTHETIC_DYNAMIC_CANDIDATE_VERIFIED"
         and result["candidate_sha256"]==REVIEWED_SCRIPT_SHA
         and result["source_sha256"]==own.EXPECTED_OWN_SOURCE_SHA256
         and result["output_sha256"]==digest(dest.read_bytes())
         and result["candidate_host_exec_or_import"] is False
         and result["separate_OS_grader_container_verified"] is True,
         "Worker result binding invalid")
    grade=own.independent_grade(own.OWN_SOURCE,dest,12)
    passed=grade["status"]=="OWN_EXACT_WALL_HEIGHT_PASS"
    need(monotonic()-started<180,"Local deadline exceeded")
    return {"status":"PASS" if passed else "EVALUATION_REJECTED",
            "candidate_executed":True,"native_worker_isolation_verified":True,
            "worker_evidence":result,"common_evaluation":grade,
            "native_artifact_published":passed,"result_sha256":digest(dest.read_bytes()),
            "elapsed_seconds":round(monotonic()-started,3)}


def write_exclusive(path,data):
    with path.open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())


def run():
    root=live.local_root()
    bundle,rows=inputs(root/"collection.sqlite3")
    need(own.verify_local_own_worker(own.IMAGE_ID).status==
         "READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON","Worker not ready")
    folder=root/EVAL_DIR
    # One evaluation directory, no retry after a partial/failed run.
    folder.mkdir(exist_ok=False)
    reports={}
    for a in p.ORDER:
        raw,final,rec=rows[a]
        claim={"arm":a,"collection_report_sha256":COLLECTION_SHA,
               "submission_sha256":digest(raw),"final_sha256":digest(final),
               "authorization":"Owner requested next native-evaluation step 2026-11-30",
               "provider_calls":0,"candidate_repair":False}
        write_exclusive(folder/(a+".claim.json"),(d.render(claim)+"\n").encode())
        try:
            with TemporaryDirectory(prefix=".eval-",dir=folder) as tmp:
                work=Path(tmp)
                if a=="I_NATIVE":
                    result=native(final,work)
                else:
                    result=own._run_arm(bundle,a,raw,{"actual_provider_receipt":{
                        "input":rec["usage"]["input_tokens"],"output":rec["usage"]["output_tokens"]}},work)
                    result["actual_provider_receipt_counts"]=result.pop("reference_counts")
                if result["status"]=="PASS":
                    staged=work/(a+".ifc")
                    need(digest(staged.read_bytes())==result["result_sha256"],"Result changed")
                    os.link(staged,folder/(a+".ifc"))
        except (ValueError,RuntimeError,OSError) as exc:
            result={"status":"EVALUATION_OR_EXECUTION_FAILED","error_class":type(exc).__name__,
                    "native_artifact_published":False}
        reports[a]={"claim":claim,"result":result}
        write_exclusive(folder/(a+".result.json"),(json.dumps(reports[a],indent=2,sort_keys=True)+"\n").encode())
        print(a,result["status"],result.get("result_sha256"),flush=True)
    need(digest(own.OWN_SOURCE.read_bytes())==own.EXPECTED_OWN_SOURCE_SHA256,"Source drift")
    all_pass=all(x["result"]["status"]=="PASS" for x in reports.values())
    parity=None
    if all_pass:
        import ifcopenshell
        from src.runner.own_common_evaluator import records
        graphs=[records(ifcopenshell.open(str(folder/(a+".ifc")))) for a in p.ORDER]
        parity={"exact_typed_graph_equal":graphs[0]==graphs[1]==graphs[2],"entity_count":len(graphs[0])}
        need(parity["exact_typed_graph_equal"],"Cross-arm native graph mismatch")
    summary={"status":"ALL_THREE_ACTUAL_RESPONSES_NATIVE_PASS" if all_pass else "PARTIAL_OR_FAILED",
             "collection_report_sha256":COLLECTION_SHA,"manifest_sha256":d.MANIFEST_SHA,
             "source_sha256":bundle.source_sha,"model":p.MODEL,"metric_origin":"surrogate",
             "real_generation_requests_prior":3,"additional_provider_calls":0,"additional_api_cost_usd":"0",
             "candidate_repair":False,"official_tasks_scored":0,"runtime_environment_matched":False,
             "native_execution_scope":"EXACT_REVIEWED_ONE_OWN_PYTHON_HASH_ONLY",
             "cross_arm_native_parity":parity,"arms":reports}
    raw=(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode()
    write_exclusive(folder/"summary.json",raw)
    print("SUMMARY_SHA256",digest(raw),summary["status"],parity,flush=True)
    return 0 if all_pass else 2


if __name__=="__main__":raise SystemExit(run())
