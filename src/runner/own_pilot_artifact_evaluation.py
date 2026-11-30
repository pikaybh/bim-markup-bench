"""Bind stored MOCK HTTP responses to one-shot OWN artifact evaluation.

No real-model authorization. Only two exact developer Python controls may
reach the already pinned OWN-only Docker worker. Other scripts stop at AST
preflight. No host execution of candidate code, external sources or feedback.
"""
from __future__ import annotations
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import (
    apply_text_submission,need,digest,_pairs,_constant,
)
from src.imperative_control.tool_policy import preflight_generated_python

ALT_CONTROL=b'''import ifcopenshell
f = ifcopenshell.open("/input/input.ifc")
for wall in f.by_type("IfcWall"):
    if wall.Name == "North Wall":
        for rep in wall.Representation.Representations:
            for item in rep.Items:
                if item.is_a("IfcExtrudedAreaSolid"):
                    item.Depth = 3.3
f.write("/output/result.ifc")
'''


def _bound_submission(ledger,slot,artifact):
    # Verify original raw HTTP artifact, frozen request, and settled receipt
    # again. This extraction is host-side and never an observation for a model.
    body=artifact["body"]
    need(digest(body)==artifact["body_sha"] and artifact["request_sha"]==slot["request_sha"],
         "Raw response binding mismatch")
    response=json.loads(body.decode("utf8","strict"),object_pairs_hook=_pairs,
                        parse_int=d.response_integer,parse_constant=_constant)
    arm=slot["arm"]
    need(response.get("object")=="response" and response.get("service_tier")=="default",
         "Invalid stored response")
    replay=p.ReceiptReplay(ledger.bundle)
    replay.next=p.ORDER.index(arm)
    replay.admit(arm,slot["count"])
    checked=replay.receive(arm,response)
    need(checked["status"]==d.TERMINAL[0] and checked==json.loads(slot["receipt"])
         and checked["response_id_sha256"]==slot["response_sha"],
         "Response receipt no longer matches")
    message=next(x for x in response["output"] if x["type"]=="message")
    raw=message["content"][0]["text"].encode("utf8","strict")
    final=apply_text_submission(arm,ledger.bundle.base(arm),raw)
    need(digest(raw)==checked["submission_sha256"] and
         len(raw)==checked["submission_bytes"] and digest(final)==checked["final_sha256"],
         "Submitted text binding mismatch")
    return raw,final,checked


def _alternate_native(final,folder):
    """Second distinct, trusted, fixed offline control; not general model code."""
    need(final==ALT_CONTROL,"Only exact alternate developer control")
    preflight_generated_python(final)
    start=monotonic()
    row={"status":"BLOCKED","candidate_executed":False,"native_artifact_published":False,
         "common_evaluation":None,"native_worker_isolation_verified":False}
    host=own.verify_local_own_worker(own.IMAGE_ID)
    row["worker_admission"]=host.report()
    if host.status!="READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON":
        row["status"]=host.status
        return row
    source=own.OWN_SOURCE
    need(digest(source.read_bytes())==own.EXPECTED_OWN_SOURCE_SHA256,"OWN source drift")
    dest=folder/"I_NATIVE.ifc"
    result=own.run_offline_own_generated_candidate(own.IMAGE_ID,final,digest(final),
              wall_seconds=15,seed=247,export_verified_own_ifc=dest)
    need(result["status"]=="OWN_SYNTHETIC_DYNAMIC_CANDIDATE_VERIFIED"
         and result["output_sha256"]==digest(dest.read_bytes())
         and result["candidate_sha256"]==digest(final)
         and result["source_sha256"]==own.EXPECTED_OWN_SOURCE_SHA256
         and result["candidate_host_exec_or_import"] is False
         and result["separate_OS_grader_container_verified"] is True,
         "Isolated worker binding mismatch")
    row.update(candidate_executed=True,native_worker_isolation_verified=True,
               status="EVALUATION_REJECTED")
    grade=own.independent_grade(source,dest,12)
    row["common_evaluation"]=grade
    if grade.get("status")=="OWN_EXACT_WALL_HEIGHT_PASS":
        need(monotonic()-start<180 and digest(source.read_bytes())==own.EXPECTED_OWN_SOURCE_SHA256,
             "OWN deadline/source gate")
        row.update(status="PASS",native_artifact_published=True,
                   result_sha256=digest(dest.read_bytes()))
    row["elapsed_seconds"]=round(monotonic()-start,3)
    return row


def evaluate_once(ledger,arm):
    """One irreversible evaluation claim, then atomic graded result commit.

    A crash retains EVALUATION_IN_FLIGHT; cannot rerun or publish partial data.
    Mock-only ledger. Output stored in SQLite, not published to external path.
    """
    need(type(ledger) is d.Ledger and arm in p.ORDER,"Mock ledger and known arm required")
    with ledger._tx() as (c,rows):
        slot=next(x for x in rows if x["arm"]==arm)
        need(slot["state"]==d.TERMINAL[0],"No validated response for evaluation")
        artifact=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(arm,)).fetchone()
        need(artifact is not None and c.execute("SELECT 1 FROM evaluation_artifacts WHERE arm=?",
             (arm,)).fetchone() is None,"Evaluation already claimed")
        raw,final,receipt=_bound_submission(ledger,slot,artifact)
        body_sha=artifact["body_sha"]
        c.execute("INSERT INTO evaluation_artifacts(arm,response_body_sha,state) VALUES(?,?,?)",
                  (arm,body_sha,"EVALUATION_IN_FLIGHT"))
    report={"arm":arm,"response_body_sha256":body_sha,
            "submission_sha256":digest(raw),"final_sha256":digest(final),
            "source_sha256":ledger.bundle.source_sha,"usage_origin":d.MODE,
            "model_launch_allowed":False,"real_model_output_execution_authorized":False,
            "official_score":None}
    blob=None
    try:
        with TemporaryDirectory(prefix="own-bound-evaluation-") as t:
            folder=Path(t)
            if arm=="I_NATIVE" and final not in (own.NATIVE_CONTROL,ALT_CONTROL):
                outcome={"status":"BLOCKED_NONCONTROL_PYTHON","candidate_executed":False,
                         "native_artifact_published":False}
            elif arm=="I_NATIVE" and final==ALT_CONTROL:
                outcome=_alternate_native(final,folder)
            else:
                # Counts are mock provider receipt counts, not local BPE.
                counts={"mock_receipt":{"input":receipt["usage"]["input_tokens"],
                                       "output":receipt["usage"]["output_tokens"]}}
                outcome=own._run_arm(ledger.bundle,arm,raw,counts,folder)
                outcome["mock_usage_counts"]=outcome.pop("reference_counts")
            report["evaluation"]=outcome
            if outcome["status"]=="PASS":
                path=folder/(arm+".ifc")
                blob=path.read_bytes()
                need(0<len(blob)<=256*1024 and digest(blob)==outcome["result_sha256"],
                     "Graded native output binding mismatch")
                state="PASS"
            else:
                state="BLOCKED" if outcome["status"].startswith("BLOCKED") else "REJECTED"
    except (ValueError,RuntimeError,OSError) as exc:
        state="REJECTED";blob=None
        report["failure_class"]=type(exc).__name__
    # Do not commit a graded artifact if source changed in the meantime.
    need(digest(own.OWN_SOURCE.read_bytes())==own.EXPECTED_OWN_SOURCE_SHA256,
         "OWN source changed after evaluation")
    with ledger._tx() as (c,_):
        ev=c.execute("SELECT * FROM evaluation_artifacts WHERE arm=?",(arm,)).fetchone()
        need(ev is not None and ev["state"]=="EVALUATION_IN_FLIGHT" and
             ev["response_body_sha"]==body_sha,"Evaluation claim changed")
        c.execute("UPDATE evaluation_artifacts SET state=?,result=?,result_sha=?,report=? WHERE arm=?",
                 (state,blob,digest(blob) if blob is not None else None,d.render(report),arm))
    return {"state":state,"report":report,"result_sha256":digest(blob) if blob is not None else None}


def export_graded(ledger,arm,destination):
    """Export already graded bytes only; never re-exec or overwrite."""
    path=Path(destination)
    need(path.is_absolute() and path.suffix.lower()==".ifc" and path.parent.is_dir()
         and not path.parent.is_symlink() and not path.is_symlink(),"Unsafe output path")
    with ledger._tx() as (c,slots):
        row=c.execute("SELECT * FROM evaluation_artifacts WHERE arm=?",(arm,)).fetchone()
        need(row is not None and row["state"]=="PASS","No graded result")
        slot=next(x for x in slots if x["arm"]==arm)
        artifact=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(arm,)).fetchone()
        raw,final,_=_bound_submission(ledger,slot,artifact)
        blob=row["result"]
        report=json.loads(row["report"])
        need(digest(blob)==row["result_sha"] and
             report["arm"]==arm and report["source_sha256"]==own.EXPECTED_OWN_SOURCE_SHA256 and
             report["response_body_sha256"]==artifact["body_sha"] and
             report["submission_sha256"]==digest(raw) and report["final_sha256"]==digest(final) and
             report["evaluation"]["status"]=="PASS" and
             report["evaluation"]["result_sha256"]==row["result_sha"] and
             report["evaluation"]["common_evaluation"]["status"]=="OWN_EXACT_WALL_HEIGHT_PASS",
             "Graded result binding corrupted")
        need(digest(own.OWN_SOURCE.read_bytes())==own.EXPECTED_OWN_SOURCE_SHA256,"OWN source drift")
    # Same-volume staged write + exclusive hard link prevents a partial
    # externally visible artifact or overwrite on write failure.
    with TemporaryDirectory(prefix=".own-export-",dir=path.parent) as tmp:
        staged=Path(tmp)/"verified.ifc"
        with staged.open("xb") as f:
            f.write(blob)
            f.flush()
            os.fsync(f.fileno())
        need(digest(staged.read_bytes())==digest(blob),"Export write mismatch")
        os.link(staged,path,follow_symlinks=False)
    return digest(blob)
