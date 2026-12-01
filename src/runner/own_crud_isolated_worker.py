"""Pinned multi-source OWN CRUD developer-control isolation.

Only the three frozen synthetic sources are regenerated internally. Only
exact, prospectively listed trusted controls are admitted. No arbitrary
source path, external corpus, model call, or host candidate execution.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import os
import re
import uuid

from src.runner.ifc_worker import _run,_verify_local_image,_inspect_config
from src.runner.generated_candidate import _limited_attach,_recover_ifc,candidate_content_sha256
from src.runner.worker_admission import verify_local_own_worker
from src.runner.one_shot_text_transport import digest,need
from src.runner.own_common_runner import IMAGE_ID
from src.runner.own_crud_cohort_evaluator import PIN
from src.imperative_control.tool_policy import preflight_generated_python
from tools.own_crud_cohort_candidate import CASES,MANIFEST,prepare
from tools.calibrate_own_crud_cohort import evaluate

ROOT=Path(__file__).resolve().parents[2]
CORE=ROOT/"src/runner/own_crud_native_core.py"
CORE_SHA="a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9"
CONTROLS={
"OWN-CRUD-C-001":b'''import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.geometry
import ifcopenshell.api.spatial
import numpy as np
f=ifcopenshell.open("/input/input.ifc")
level=f.by_type("IfcBuildingStorey")[0]
body=next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
wall=ifcopenshell.api.root.create_entity(f,ifc_class="IfcWall",name="New Annex Wall")
rep=ifcopenshell.api.geometry.add_wall_representation(f,context=body,length=3.5,height=2.6,thickness=0.2)
ifcopenshell.api.geometry.assign_representation(f,product=wall,representation=rep)
mat=np.eye(4)
mat[:3,3]=[-1.,5.,0.]
ifcopenshell.api.geometry.edit_object_placement(f,product=wall,matrix=mat)
ifcopenshell.api.spatial.assign_container(f,products=[wall],relating_structure=level)
f.write("/output/result.ifc")
''',
"OWN-CRUD-U-001":b'''import ifcopenshell
f=ifcopenshell.open("/input/input.ifc")
wall=next(w for w in f.by_type("IfcWall") if w.Name=="West Screen")
solid=next(x for rep in wall.Representation.Representations for x in rep.Items if x.is_a("IfcExtrudedAreaSolid"))
assert solid.Depth==2.4
solid.Depth=2.85
f.write("/output/result.ifc")
''',
"OWN-CRUD-D-001":b'''import ifcopenshell
import ifcopenshell.api.root
f=ifcopenshell.open("/input/input.ifc")
wall=next(w for w in f.by_type("IfcWall") if w.Name=="Temporary Partition")
ifcopenshell.api.root.remove_product(f,product=wall)
f.write("/output/result.ifc")
'''}
# Reviewer-owned control allowlist, not model admission.
CONTROL_SHA={a:digest(b) for a,b in CONTROLS.items()}

def bind(task_id,script,expected_script_sha):
    need(digest(MANIFEST.read_bytes())==PIN and digest(CORE.read_bytes())==CORE_SHA,
         "Cohort or grader core pin changed")
    need(type(task_id) is str and task_id in CONTROLS,"Unknown OWN task")
    need(candidate_content_sha256(script)==expected_script_sha==CONTROL_SHA[task_id]
         and script==CONTROLS[task_id],"Only exact trusted control for this task")
    preflight_generated_python(script)
    m=json.loads(MANIFEST.read_bytes())
    entry=next(x for x in m["cases"] if x["task_id"]==task_id)
    case=next(x for x in CASES if x["id"]==task_id)
    need(digest(json.dumps(case,sort_keys=True).encode())==entry["case_spec_sha256"],
         "Frozen task specification changed")
    return case,entry

def base_args(name):
    return ["docker","create","--pull=never","--name="+name,
        "--network=none","--read-only","--user=65534:65534",
        "--cap-drop=ALL","--security-opt=no-new-privileges:true",
        "--pids-limit=1","--memory=512m","--memory-swap=512m",
        "--cpus=0.75","--ipc=none","--cgroupns=private",
        "--ulimit=nofile=64:64","--ulimit=fsize=33554432:33554432",
        "--ulimit=core=0:0","--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=16m",
        "--log-driver=json-file","--log-opt=max-size=1m","--log-opt=max-file=1",
        "--env=HOME=/tmp","--env=OPENBLAS_NUM_THREADS=1",
        "--env=OMP_NUM_THREADS=1","--env=MKL_NUM_THREADS=1",
        "--env=NUMEXPR_NUM_THREADS=1"]

def mount(path,target):
    return "--mount=type=bind,source="+str(path)+",target="+target+",readonly"

def inspect_exact(cid,command,mounts,*,candidate):
    if candidate:_inspect_config(cid,IMAGE_ID,True)
    result=_run(["docker","inspect",cid])
    need(result.returncode==0,"Inspect failed")
    data=json.loads(result.stdout)
    need(type(data) is list and len(data)==1,"Invalid inspection")
    x=data[0];h=x["HostConfig"];cfg=x["Config"]
    actual={m["Destination"]:(m["Type"],m["RW"]) for m in x["Mounts"]}
    need(len(x["Mounts"])==len(mounts) and actual=={k:("bind",False) for k in mounts},
         "Unexpected mount inventory")
    # HostConfig.Mounts retains the exact original requested bind paths on
    # Docker Desktop; reject alternate host paths before any execution.
    requested={m["Target"]:os.path.normcase(os.path.normpath(m["Source"]))
               for m in h.get("Mounts",[]) if m.get("Type")=="bind" and m.get("ReadOnly") is True}
    need(requested=={k:os.path.normcase(os.path.normpath(str(v))) for k,v in mounts.items()},
         "Unexpected bind source path")
    env={v.split("=",1)[0] for v in cfg.get("Env",[])}
    allowed={"PATH","LANG","GPG_KEY","PYTHON_VERSION","PYTHON_SHA256","PYTHONDONTWRITEBYTECODE",
             "PYTHONUNBUFFERED","PYTHONNOUSERSITE","PIP_NO_CACHE_DIR","OPENBLAS_NUM_THREADS",
             "OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","HOME"}
    need(env<=allowed,"Unexpected worker environment")
    need(x["Image"]==IMAGE_ID and h["NetworkMode"]=="none" and h["ReadonlyRootfs"] is True
         and h["Privileged"] is False and h.get("CapDrop")==["ALL"] and not h.get("CapAdd")
         and any("no-new-privileges" in s for s in h["SecurityOpt"])
         and all("unconfined" not in s for s in h["SecurityOpt"])
         and cfg["User"]=="65534:65534" and h["IpcMode"]=="none"
         and h["PidsLimit"]==1 and h["Memory"]==h["MemorySwap"]==536870912
         and h["NanoCpus"]==750000000 and h.get("CgroupnsMode")=="private"
         and h.get("PidMode") in ("","private",None)
         and not h.get("Devices") and not h.get("DeviceRequests")
         and cfg["Entrypoint"]==["/usr/local/bin/python3"] and cfg["Cmd"]==command,
         "Container isolation policy mismatch")
    tmp=h["Tmpfs"]
    need(set(tmp)==({"/tmp","/output"} if candidate else {"/tmp"}) and
         all(all(flag in val for flag in ("nosuid","nodev","noexec")) for val in tmp.values())
         and "size=16m" in tmp["/tmp"] and (not candidate or "size=64m" in tmp["/output"]),
         "Unexpected writable tmpfs policy")
    log=h["LogConfig"]
    need(log["Type"]=="json-file" and log["Config"]=={"max-size":"1m","max-file":"1"},
         "Unexpected log quota")
    limits={u["Name"]:(u["Soft"],u["Hard"]) for u in h["Ulimits"]}
    need(limits.get("nofile")== (64,64) and limits.get("fsize")== (33554432,33554432)
         and limits.get("core")== (0,0),"Unexpected ulimit")

def isolated_run(command,mounts,*,candidate,wall_seconds,capture=None,events=None):
    name="bim-bench-own-crud-"+uuid.uuid4().hex[:16]
    cid=None
    try:
        args=base_args(name)
        if candidate:args+=["--tmpfs=/output:rw,nosuid,nodev,noexec,size=64m"]
        args += [mount(path,target) for target,path in mounts.items()]
        args += ["--entrypoint=/usr/local/bin/python3",IMAGE_ID,*command]
        if events is not None:events("CREATE_STARTED")
        created=_run(args,timeout=15)
        need(created.returncode==0,"Local container creation failed")
        cid=created.stdout.strip()
        need(re.fullmatch("[a-f0-9]{64}",cid),"Invalid container ID")
        if events is not None:events("CREATED")
        inspect_exact(cid,command,mounts,candidate=candidate)
        if events is not None:events("PRESTART_VERIFIED")
        if events is not None:events("ATTACH_STARTED")
        result=(_limited_attach(cid,wall_seconds) if capture is None else
                _limited_attach(cid,wall_seconds,capture=capture))
        if events is not None:events("ATTACH_RETURNED")
        need(result.returncode==0,"Isolated program failed")
        return result.stdout
    finally:
        if events is not None:events("CLEANUP_STARTED")
        cleanup=_run(["docker","rm","--force",name],timeout=12)
        if cid is not None:need(cleanup.returncode==0,"Own container cleanup failed")
        if events is not None:events("CLEANUP_CONFIRMED" if cleanup.returncode==0 else "CLEANUP_UNCONFIRMED")
        # No later grader call until this finally block has completed.

def run_control(task_id,script,expected_script_sha):
    case,entry=bind(task_id,script,expected_script_sha)
    return _run_bound(task_id,script,expected_script_sha,case,entry)


# Narrow reviewed exception for the immutable responses of the completed run.
ACTUAL_REPORT_SHA="7d449c6e80999d02fe60bbeab330a6eef7d2a003d3857664735f3ea3ea1879bc"
ACTUAL_SCRIPT_SHA={
    "OWN-CRUD-C-001":"5236ebf423dfa81a02b61ff6e8f3ac0b6730535b20d9f31676cdcca04eeb29b1",
    "OWN-CRUD-U-001":"5faf3bc9b60ecf38df628dab18596df8502e638c1c73e2b55fcb982f8514ede6",
    "OWN-CRUD-D-001":"7722f8cdc0d1b7011b686baddd7ea2cd374c8996715c1f6ae8fd4564d0c0f9c4",
}

def bind_actual(task_id,script,expected_script_sha):
    need(digest(MANIFEST.read_bytes())==PIN and digest(CORE.read_bytes())==CORE_SHA,
         "Cohort or grader pin changed")
    need(task_id in ACTUAL_SCRIPT_SHA and candidate_content_sha256(script)==
         expected_script_sha==ACTUAL_SCRIPT_SHA[task_id],"Actual script review pin mismatch")
    raw=(ROOT/"reports/g3_own_crud_luna_actual_collection_20261130.json").read_bytes()
    need(digest(raw)==ACTUAL_REPORT_SHA,"Actual collection pin mismatch")
    report=json.loads(raw)
    slot=report["slots"][task_id+"/I_NATIVE"]
    need(slot["receipt"]["final_sha256"]==expected_script_sha and
         slot["receipt"]["status"]=="TEXT_VALIDATED_NATIVE_EXECUTION_NOT_AUTHORIZED",
         "Actual receipt mismatch")
    preflight_generated_python(script)
    entry=next(x for x in json.loads(MANIFEST.read_bytes())["cases"] if x["task_id"]==task_id)
    case=next(x for x in CASES if x["id"]==task_id)
    need(digest(json.dumps(case,sort_keys=True).encode())==entry["case_spec_sha256"] and
         slot["source_sha256"]==entry["source_sha256"],"Actual task pin mismatch")
    return case,entry


def run_reviewed_actual(task_id,script,expected_script_sha,destination):
    case,entry=bind_actual(task_id,script,expected_script_sha)
    need(destination.is_absolute() and destination.suffix==".ifc" and
         destination.parent.is_dir() and not destination.parent.is_symlink() and
         not destination.exists() and not destination.is_symlink(),"Fresh result path required")
    return _run_bound(task_id,script,expected_script_sha,case,entry,actual_destination=destination)


def _run_bound(task_id,script,expected_script_sha,case,entry,*,actual_destination=None):
    need(verify_local_own_worker(IMAGE_ID).status==
         "READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON","Pinned local worker unavailable")
    _verify_local_image(IMAGE_ID)
    with TemporaryDirectory(prefix="bim-own-crud-") as t:
        root=Path(t)
        input_dir=root/"input";task_dir=root/"task"
        input_dir.mkdir();task_dir.mkdir()
        source,bundle=prepare(case,input_dir)
        need(bundle.source_sha==entry["source_sha256"],"Regenerated source pin mismatch")
        candidate=task_dir/"solution.py";candidate.write_bytes(script)
        source.chmod(0o444);candidate.chmod(0o444)
        # No reference, evaluator, credentials, or other source mounted.
        raw=isolated_run(["/opt/ifc_worker/run_candidate.py"],
                         {"/input":input_dir,"/task":task_dir},candidate=True,wall_seconds=15)
        output=_recover_ifc(raw)
        need(digest(source.read_bytes())==entry["source_sha256"] and
             digest(candidate.read_bytes())==expected_script_sha,"Source or script changed")
        # Candidate namespace removed BEFORE grading. Stage only source/result
        # and trusted evaluator; never mount candidate Python in grader.
        srcdir=root/"grading_source";outdir=root/"grading_result";gradedir=root/"grader"
        for path in (srcdir,outdir,gradedir):path.mkdir()
        original=srcdir/"source.ifc";original.write_bytes(source.read_bytes())
        result=outdir/"candidate.ifc";result.write_bytes(output)
        core=gradedir/"core.py";core.write_bytes(CORE.read_bytes())
        need(digest(core.read_bytes())==CORE_SHA,"Staged grader core drift")
        params=gradedir/"case.json"
        params.write_text(json.dumps({"case":case,"source_sha":entry["source_sha256"]},sort_keys=True),encoding="utf8")
        wrapper=gradedir/"grade.py"
        wrapper.write_text('from pathlib import Path\nimport json\nfrom core import evaluate_native\np=json.loads(Path("/grader/case.json").read_text())\nprint(json.dumps(evaluate_native(p["case"],Path("/source/source.ifc"),Path("/submission/candidate.ifc"),p["source_sha"]),sort_keys=True))\n',encoding="utf8")
        if actual_destination is not None:
            wrapper.write_text('from pathlib import Path\nimport json\nfrom core import evaluate_native\np=json.loads(Path("/grader/case.json").read_text())\ntry:\n r=evaluate_native(p["case"],Path("/source/source.ifc"),Path("/submission/candidate.ifc"),p["source_sha"])\nexcept (ValueError,RuntimeError,IndexError,KeyError) as exc:\n r={"status":"OWN_CRUD_NATIVE_REJECTED","reason":str(exc)[:240]}\nprint(json.dumps(r,sort_keys=True))\n',encoding="utf8")
        grade_raw=isolated_run(["/grader/grade.py"],
                              {"/source":srcdir,"/submission":outdir,"/grader":gradedir},
                              candidate=False,wall_seconds=15)
        grade=json.loads(grade_raw)
        if actual_destination is not None and grade.get("status")=="OWN_CRUD_NATIVE_REJECTED":
            return {"status":"ACTUAL_NATIVE_GRADE_REJECTED","task_id":task_id,
                    "grade":grade,"result_sha256":digest(output),"candidate_executed":True,
                    "candidate_removed_before_grader":True,"native_artifact_published":False}
        need(grade["status"]=="OWN_CRUD_NATIVE_PASS" and grade["task_id"]==task_id,
             "Isolated grade did not pass")
        host=evaluate(task_id,source,result)
        need(host==grade,"Host and isolated independent grade differ")
        need(digest(original.read_bytes())==entry["source_sha256"] and
             digest(result.read_bytes())==digest(output) and
             digest(core.read_bytes())==CORE_SHA,"Grading artifact drift")
        if actual_destination is not None:
            # Publish only a successfully graded result, staged on destination volume.
            with TemporaryDirectory(prefix=".actual-ifc-",dir=actual_destination.parent) as tmp:
                staged=Path(tmp)/"result.ifc"
                with staged.open("xb") as f:
                    f.write(output);f.flush();os.fsync(f.fileno())
                need(digest(staged.read_bytes())==digest(output),"Export hash mismatch")
                os.link(staged,actual_destination)
        return {"status":"ISOLATED_REVIEWED_ACTUAL_PASS" if actual_destination is not None
                         else "ISOLATED_TRUSTED_CONTROL_PASS","task_id":task_id,
                "source_sha256":entry["source_sha256"],"script_sha256":expected_script_sha,
                "result_sha256":digest(output),"grade":grade,"host_grade_equal":True,
                "pinned_image":IMAGE_ID,"grader_core_sha256":CORE_SHA,
                "candidate_prestart_inspected":True,"grader_prestart_inspected":True,
                "candidate_removed_before_grader":True,"candidate_script_mounted_in_grader":False,
                "grader_mounted_in_candidate":False,"host_candidate_execution":False,
                "model_generated_code_authorized":actual_destination is not None,
                "provider_calls":0}

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--write-report",action="store_true")
    args=parser.parse_args()
    rows={}
    for task,code in CONTROLS.items():
        try:row=run_control(task,code,CONTROL_SHA[task])
        except (ValueError,RuntimeError,OSError) as exc:
            row={"status":"BLOCKED_OR_REJECTED","task_id":task,"reason":str(exc)[:250]}
        rows[task]=row
        print(task,json.dumps(row,sort_keys=True),flush=True)
    n=sum(row["status"]=="ISOLATED_TRUSTED_CONTROL_PASS" for row in rows.values())
    report={"status":"ALL_ISOLATED_CONTROLS_PASS" if n==3 else "PARTIAL_OR_BLOCKED",
            "manifest_sha256":PIN,"grader_core_sha256":CORE_SHA,"slots":3,"passed":n,
            "provider_calls":0,"official_tasks_scored":0,"general_generated_code_admission":False,
            "arms":rows}
    if args.write_report:
        raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
        path=ROOT/"reports/g3_own_crud_isolated_controls_20261130.json"
        with path.open("xb") as f:f.write(raw)
        print("REPORT_SHA256",digest(raw))
    return 0 if n==3 else 2

if __name__=="__main__":raise SystemExit(main())
