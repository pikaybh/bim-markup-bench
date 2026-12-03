"""Common offline one-shot runner, limited to one fixed OWN synthetic task.

This is NOT a live-model runner. The three authoring routes use the same
literal submission envelope and exact reference-token budgets. Python may
execute ONLY the pinned developer control via the existing OWN Docker gate.
No host candidate execution, arbitrary source, external scorer, or paid API.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from src.runner.compact_source_access_candidate import CompactSourceBundle,ALL_NAMES
from src.runner.matched_source_access_candidate import render,INPUT_CAP,OUTPUT_CAP
from src.runner.one_shot_text_transport import (
    FILES,OneShotTextSession,MAX_SUBMISSION_BYTES,MAX_WALL_SECONDS,
    digest,need,_lines,
)
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument
from src.imperative_control.tool_policy import preflight_generated_python
from src.runner.ifc_worker import OWN_SOURCE
from src.runner.generated_candidate import run_offline_own_generated_candidate
from src.runner.worker_admission import EXPECTED_OWN_SOURCE_SHA256,verify_local_own_worker

ROOT=Path(__file__).resolve().parents[2]
ARMS=("D_FULL","D_MANAGED","I_NATIVE")
TASK={"task_id":"OWN-G3-WALL-HEIGHT-001","input_file":"input.ifc",
      "instruction":"Change only North Wall height from 3.0 m to 3.3 m. Do not modify any other IFC object, identity, relationship or geometry."}
IMAGE_ID="sha256:2ce0d57dff6ea443c7f5ffffd29cf8b1b50a141b77574aae5ca4646f45f3a1ee"
NATIVE_CONTROL=b'''import ifcopenshell
model = ifcopenshell.open("/input/input.ifc")
wall = model.by_type("IfcWall")[0]
solid = next(item for rep in wall.Representation.Representations
             for item in rep.Items if item.is_a("IfcExtrudedAreaSolid"))
solid.Depth = 3.3
model.write("/output/result.ifc")
'''


def prepare():
    return CompactSourceBundle(OWN_SOURCE,TASK,source_sha=EXPECTED_OWN_SOURCE_SHA256)


def packet(bundle,arm):
    # Small OWN source fits complete static shared context; unlike the
    # larger public cases, no retrieval calls or deferred references here.
    shared=bundle.shared()
    shared["guidance"]=(
        "All five source/reference texts are provided in full and immutable. "
        "full.xml is native graph v3; managed.xml is source-backed; input.ifc "
        "is native STEP. No source tool calls. Submit exactly one JSON "
        "envelope: filename,base_sha256,edits with start,end,text (zero-based "
        "half-open LF line spans of the initial editable file), sorted "
        "nonoverlapping. Empty Python target has line range [0,0). "
        "No BIM authoring API for XML; no repair or feedback."
    )
    shared["source_text"]={n:bundle.files[n].raw.decode("utf8") for n in ALL_NAMES}
    treatment=bundle.arm_contract(arm)
    if arm=="I_NATIVE":
        treatment["authoring"]+=" Read /input/input.ifc and write /output/result.ifc."
    return render({"shared":shared,"treatment":treatment})


def developer_submissions(bundle):
    """Trusted test control, deliberately separate from packet construction."""
    out={}
    for arm in ARMS:
        base=bundle.base(arm)
        if arm=="I_NATIVE":
            edit={"start":0,"end":0,"text":NATIVE_CONTROL.decode()}
        else:
            field='extrusionDepth="3.0"' if arm=="D_FULL" else 'height="3"'
            matches=[(i,line) for i,line in enumerate(_lines(base))
                     if "<Wall " in line and field in line]
            need(len(matches)==1,"OWN wall control mismatch")
            i,line=matches[0]
            edit={"start":i,"end":i+1,
                  "text":line.replace(field,field.split("=")[0]+'="3.3"')}
        out[arm]=render({"filename":FILES[arm],"base_sha256":digest(base),
                         "edits":[edit]}).encode("utf8")
    return out


def reference_counts(python,texts):
    p=Path(python)
    need(p.is_absolute() and p.is_file(),"Explicit reference tokenizer interpreter required")
    process=subprocess.run([str(p),str(ROOT/"tools/reference_tokenizer_worker.py")],
        input=render(texts).encode("utf8"),capture_output=True,timeout=90,check=True)
    result=json.loads(process.stdout.decode("utf8"))
    from tools.reference_tokenizer_worker import VERSION,ENCODINGS
    need(result.get("package_version")==VERSION and result.get("encoding_sha256")==ENCODINGS,
         "Reference tokenizer identity mismatch")
    need(set(result["counts"])==set(texts),"Tokenizer response inventory mismatch")
    for key,value in texts.items():
        row=result["counts"][key]
        raw=value.encode("utf8")
        need(row["sha256"]==digest(raw) and row["utf8_bytes"]==len(raw),
             "Tokenizer response digest/size mismatch")
        for enc in result["encoding_sha256"]:
            need(type(row[enc]) is int and row[enc]>=0,"Invalid reference count")
    return result


def independent_grade(source,result,timeout):
    # Separate trusted process, no candidate script mounted or invoked.
    env={"PYTHONUTF8":"1","PYTHONIOENCODING":"utf-8","PYTHONNOUSERSITE":"1",
         "PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1"}
    for k in ("SYSTEMROOT","WINDIR","COMSPEC","TEMP","TMP","USERPROFILE","PATH"):
        if k in os.environ:env[k]=os.environ[k]
    process=subprocess.run([sys.executable,str(Path(__file__).with_name("own_common_evaluator.py")),
                            str(source),str(result)],env=env,cwd=str(ROOT),
                           capture_output=True,timeout=timeout)
    if process.returncode!=0:return {"status":"OWN_EVALUATION_REJECTED"}
    grade=json.loads(process.stdout.decode("utf8"))
    need(grade.get("status")=="OWN_EXACT_WALL_HEIGHT_PASS","Unexpected grader response")
    return grade


def _run_arm(bundle,arm,raw,counts,folder):
    """Host-only orchestration. Output publication happens after common grade."""
    start=monotonic()
    row={"arm":arm,"source_sha256":bundle.source_sha,
         "submission_sha256":digest(raw),"submission_bytes":len(raw),
         "reference_counts":counts,"status":"SUBMISSION_REJECTED",
         "attempts":1,"feedback_rounds":0,"candidate_executed":False,
         "text_submission_accepted":False,"native_artifact_published":False,
         "common_evaluation":None}
    def remaining():
        value=MAX_WALL_SECONDS-(monotonic()-start)
        need(value>0,"Overall local deadline exceeded")
        return value
    def source_check():
        need(OWN_SOURCE.is_file() and not OWN_SOURCE.is_symlink() and
             digest(OWN_SOURCE.read_bytes())==EXPECTED_OWN_SOURCE_SHA256,
             "OWN source changed")
    try:
        if not (len(raw)<=MAX_SUBMISSION_BYTES and all(
                r["input"]<=INPUT_CAP and r["output"]<=OUTPUT_CAP
                for r in counts.values())):
            row["status"]="REFERENCE_BUDGET_REJECTED"
            return row
        if arm=="I_NATIVE":
            session=OneShotTextSession(arm,bundle.base(arm),preflight_generated_python)
            accepted=session.submit(raw)
            row.update(text_submission_accepted=True,python_syntax_preflight_pass=True,
                       final_document_sha256=accepted.final_sha256,
                       final_document_bytes=accepted.final_document_bytes)
            # Do not turn this calibration into a new arbitrary-code API.
            if accepted.final_bytes!=NATIVE_CONTROL:
                row["status"]="BLOCKED_NONCONTROL_PYTHON"
                return row
            host=verify_local_own_worker(IMAGE_ID)
            row["worker_admission"]=host.report()
            if host.status!="READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON":
                row["status"]=host.status
                return row
        else:
            session=OfflineDeclarativeDocument(arm,OWN_SOURCE,source_sha=bundle.source_sha)
            need(session.base==bundle.base(arm),"Packet/authoring baseline mismatch")
            accepted=session.submit(raw)
        row["text_submission_accepted"]=True
        row["final_document_sha256"]=accepted.final_sha256
        row["final_document_bytes"]=accepted.final_document_bytes
        row["status"]="EXECUTION_REJECTED"
        with TemporaryDirectory(prefix=".own-arm-",dir=folder) as td:
            staged=Path(td)/"result.ifc"
            source_check();remaining()
            if arm=="I_NATIVE":
                # Existing worker is pinned, limited, and independently
                # inspects isolation before start. No new host exec path.
                result=run_offline_own_generated_candidate(
                    IMAGE_ID,accepted.final_bytes,accepted.final_sha256,
                    wall_seconds=15,seed=247,export_verified_own_ifc=staged)
                need(result.get("status")=="OWN_SYNTHETIC_DYNAMIC_CANDIDATE_VERIFIED"
                     and result.get("output_sha256")==digest(staged.read_bytes()),
                     "OWN worker result mismatch")
                row["candidate_executed"]=True
                row["native_worker_isolation_verified"]=True
            else:
                session.compile_accepted(staged)
                row["candidate_executed"]=True
                row["native_worker_isolation_verified"]=False
            source_check()
            row["status"]="EVALUATION_REJECTED"
            grade=independent_grade(OWN_SOURCE,staged,min(12,remaining()))
            row["common_evaluation"]=grade
            if grade.get("status")!="OWN_EXACT_WALL_HEIGHT_PASS":return row
            source_check();remaining()
            dest=folder/(arm+".ifc")
            # No overwrites or ungraded publication, even on timeout.
            result_sha=digest(staged.read_bytes())
            os.link(staged,dest,follow_symlinks=False)
            row.update(status="PASS",native_artifact_published=True,result_sha256=result_sha)
        return row
    except (ValueError,RuntimeError,OSError,subprocess.SubprocessError) as exc:
        row["failure_class"]=type(exc).__name__
        return row
    finally:
        row["elapsed_seconds"]=round(monotonic()-start,3)


def run_owned(folder,tokenizer_python,*,submissions=None):
    """Only trusted offline calibration; never returns model-call authority."""
    folder=Path(folder)
    need(folder.is_absolute() and not folder.exists() and not folder.is_symlink(),
         "Fresh absolute output directory required")
    bundle=prepare()
    packets={a:packet(bundle,a) for a in ARMS}
    raw=developer_submissions(bundle) if submissions is None else submissions
    need(type(raw) is dict and set(raw)==set(ARMS),"Exact three-arm controls required")
    # The public runner only accepts bounded UTF-8 offline control envelopes.
    # Invalid envelopes below this transport limit still consume the attempt.
    need(all(type(v) is bytes and len(v)<=2*MAX_SUBMISSION_BYTES for v in raw.values()),
         "Bounded control submissions required")
    texts={a+"/input":packets[a] for a in ARMS}
    texts.update({a+"/output":raw[a].decode("utf8","strict") for a in ARMS})
    counted=reference_counts(tokenizer_python,texts)
    folder.mkdir(parents=True,exist_ok=False)
    report={"scope":"OWN_SYNTHETIC_OFFLINE_DEVELOPER_CONTROL",
            "task_id":TASK["task_id"],"source_sha256":bundle.source_sha,
            "shared_observation_sha256":digest(render(json.loads(packets["D_FULL"])["shared"]).encode()),
            "reference_tokenizer":{k:v for k,v in counted.items() if k!="counts"},
            "input_cap":INPUT_CAP,"output_cap":OUTPUT_CAP,"submission_byte_cap":MAX_SUBMISSION_BYTES,
            "local_wall_seconds_cap":MAX_WALL_SECONDS,"python_worker_wall_seconds_cap":15,
            "runtime_environment_matched":False,
            "model_calls":0,"actual_provider_tokens":None,"official_tasks_scored":0,
            "model_launch_allowed":False,"protocol_registered":False,
            "arms":{}}
    for arm in ARMS:
        need(json.loads(packets[arm])["shared"]==json.loads(packets["D_FULL"])["shared"],
             "Common observation mismatch")
        c={enc:{"input":counted["counts"][arm+"/input"][enc],
                "output":counted["counts"][arm+"/output"][enc]}
           for enc in counted["encoding_sha256"]}
        row=_run_arm(bundle,arm,raw[arm],c,folder)
        row["request_sha256"]=counted["counts"][arm+"/input"]["sha256"]
        report["arms"][arm]=row
    need(digest(OWN_SOURCE.read_bytes())==EXPECTED_OWN_SOURCE_SHA256,"Original source changed")
    report["status"]="PASS_ALL_THREE" if all(r["status"]=="PASS" for r in report["arms"].values()) else "PARTIAL_OR_BLOCKED"
    return report


def main():
    import argparse
    parser=argparse.ArgumentParser(description="Fixed OWN offline developer calibration, no live model")
    parser.add_argument("--tokenizer-python",required=True)
    parser.add_argument("--output-folder",type=Path,required=True)
    args=parser.parse_args()
    report=run_owned(args.output_folder,args.tokenizer_python)
    raw=(json.dumps(report,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode("utf8")
    with (args.output_folder/"report.json").open("xb") as stream:
        stream.write(raw)
    print(raw.decode("utf8"))
    return 0 if report["status"]=="PASS_ALL_THREE" else 2


if __name__=="__main__":raise SystemExit(main())
