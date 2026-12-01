"""Six-source trusted developer controls and separated native grading.

No actual model admission. Reuses only the pinned, inspected local worker.
All three arms use the identical isolated native grader; XML compilation
remains on the trusted host. Never run arbitrary supplied Python.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
from lxml import etree
from src.runner import own_crud_isolated_worker as worker
from src.runner.one_shot_text_transport import digest,need
from src.runner.own_crud_native_core import evaluate_native
from src.runner.generated_candidate import _recover_ifc,candidate_content_sha256
from src.imperative_control.tool_policy import preflight_generated_python
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument,editable_document
from src.runtime.managed_projected_state import Q as MQ
from tools import creation_guidance_ablation as a
from tools.creation_guidance_ablation_collection import PIN
from tools.own_crud_cohort_candidate import guid
from tools.calibrate_own_crud_cohort import envelope,xml
from tests.test_object_graph_crud_controls import authored_wall

CORE_SHA=a.CORE_SHA
ROOT=a.ROOT
REPORT=ROOT/"reports/g3_creation_guidance_isolated_controls_20261201.json"
# Exact script pins reviewed before worker execution.
SCRIPT_SHA={
    "OWN-GUIDE-PAIR-001":"db3f7906b6c68215d2bd69a81193a3032c72de30da1c8dd6108a55bfe4f3f42f",
    "OWN-GUIDE-PAIR-002":"8975ce23a073d290b0fd6e04af093a0059dfface075b3c772a898ea7f9b6aa74",
    "OWN-GUIDE-PAIR-003":"6c1a12af2da180be6e7058578ed4b12bdb35992fdf9aea1e2690d8a8caa7b8d4",
    "OWN-GUIDE-PAIR-004":"af6a48fc61a383f883dbddb44a96c683f53741ba596716d2c61390f5deedd39e",
    "OWN-GUIDE-PAIR-005":"7c5ec22502fe2cc0af54d474158f06314b5e909f1746db72f39f29a0e83c02d7",
    "OWN-GUIDE-PAIR-006":"80835fbf253bf6a13917ace7cf58b2f673696895eabdebc072cf303533aab524",
}


def control_script(case):
    c=case["create"]
    x,y,z=c["origin"]
    return f'''import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.geometry
import ifcopenshell.api.spatial
import numpy as np
f=ifcopenshell.open("/input/input.ifc")
level=f.by_type("IfcBuildingStorey")[0]
body=next(c for c in f.by_type("IfcGeometricRepresentationSubContext") if c.ContextIdentifier=="Body")
wall=ifcopenshell.api.root.create_entity(f,ifc_class="IfcWall",name="New Wall")
wall.GlobalId="{guid(case,"new-wall")}"
rep=ifcopenshell.api.geometry.add_wall_representation(f,context=body,length={c["length"]!r},height={c["height"]!r},thickness={c["thickness"]!r})
ifcopenshell.api.geometry.assign_representation(f,product=wall,representation=rep)
mat=np.eye(4)
mat[:3,3]=[{x!r},{y!r},{z!r}]
ifcopenshell.api.geometry.edit_object_placement(f,product=wall,matrix=mat)
ifcopenshell.api.spatial.assign_container(f,products=[wall],relating_structure=level)
f.write("/output/result.ifc")
'''.encode()


def bind(task,script,sha):
    need(digest(a.MANIFEST.read_bytes())==PIN and digest(worker.CORE.read_bytes())==CORE_SHA,
         "Manifest or grader changed")
    cases={c["id"]:c for c in a.cases()}
    need(type(task) is str and task in cases and task in SCRIPT_SHA,"Unknown control")
    case=cases[task]
    entry=next(e for e in json.loads(a.MANIFEST.read_bytes())["cases"] if e["task_id"]==task)
    need(digest(json.dumps(case,sort_keys=True).encode())==entry["case_spec_sha256"],"Task changed")
    need(type(script) is bytes and script==control_script(case) and
         candidate_content_sha256(script)==sha==SCRIPT_SHA[task],"Exact trusted script required")
    preflight_generated_python(script)
    return case,entry


def check_worker():
    need(worker.verify_local_own_worker(worker.IMAGE_ID).status==
         "READY_FOR_TRUSTED_OWN_PROBE_ONLY_NOT_GENERATED_PYTHON","Pinned local worker unavailable")
    worker._verify_local_image(worker.IMAGE_ID)


def grade(case,entry,source,output,folder):
    folder.mkdir()
    src=folder/"source";res=folder/"submission";g=folder/"grader"
    for path in (src,res,g):path.mkdir()
    original=src/"source.ifc";original.write_bytes(source.read_bytes())
    result=res/"candidate.ifc";result.write_bytes(output)
    core=g/"core.py";core.write_bytes(worker.CORE.read_bytes())
    need(digest(original.read_bytes())==entry["source_sha256"] and
         digest(core.read_bytes())==CORE_SHA,"Grader staging drift")
    (g/"case.json").write_text(json.dumps({"case":case,"source_sha":entry["source_sha256"]},sort_keys=True),encoding="utf8")
    (g/"grade.py").write_text('from pathlib import Path\nimport json\nfrom core import evaluate_native\np=json.loads(Path("/grader/case.json").read_text())\ntry:\n r=evaluate_native(p["case"],Path("/source/source.ifc"),Path("/submission/candidate.ifc"),p["source_sha"])\nexcept (ValueError,RuntimeError,IndexError,KeyError) as exc:\n r={"status":"OWN_CRUD_NATIVE_REJECTED","reason":str(exc)[:240]}\nprint(json.dumps(r,sort_keys=True))\n',encoding="utf8")
    raw=worker.isolated_run(["/grader/grade.py"],{"/source":src,"/submission":res,"/grader":g},
                            candidate=False,wall_seconds=15)
    isolated=json.loads(raw)
    try:host=evaluate_native(case,original,result,entry["source_sha256"])
    except (ValueError,RuntimeError,IndexError,KeyError) as exc:
        host={"status":"OWN_CRUD_NATIVE_REJECTED","reason":str(exc)[:240]}
    need(isolated==host,"Host and isolated native grade differ")
    need(digest(original.read_bytes())==entry["source_sha256"] and
         digest(result.read_bytes())==digest(output) and digest(core.read_bytes())==CORE_SHA,
         "Grading artifacts changed")
    return {"grade":isolated,"host_grade_equal":True,"result_sha256":digest(output),
            "grader_prestart_inspected":True}


def xml_result(case,source,bundle,arm,path):
    doc=OfflineDeclarativeDocument(arm,source,source_sha=bundle.source_sha)
    need(doc.base==bundle.base(arm),"Compiler source drift")
    if arm=="D_FULL":
        raw,_=authored_wall(doc.base,guid(case,"new-wall"),**case["create"])
    else:
        root=etree.fromstring(doc.base);els=root.find(MQ+"Elements")
        x,y,z=case["create"]["origin"]
        etree.SubElement(els,MQ+"Wall",id="new_wall",level=els[0].get("level"),
            x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),
            y2=str(y),z2=str(z),height=str(case["create"]["height"]),
            thickness=str(case["create"]["thickness"]))
        raw=xml(root)
    sub=envelope(arm,doc.base,editable_document(arm,raw))
    doc.submit(sub);doc.compile_accepted(path)
    return path.read_bytes(),digest(sub)


def run_control(task,script,sha):
    case,entry=bind(task,script,sha)
    check_worker()
    with TemporaryDirectory(prefix="bim-own-guidance-") as t:
        root=Path(t);inp=root/"input";inp.mkdir()
        source,bundle=a.prepare(case,inp)
        need(bundle.source_sha==entry["source_sha256"] and
             digest(source.read_bytes())==entry["source_sha256"],"Source drift")
        need(list(inp.iterdir())==[source],"Unexpected source mount contents")
        taskdir=root/"task";taskdir.mkdir()
        path=taskdir/"solution.py";path.write_bytes(script)
        # Candidate sees only input and its exact script. The worker removes
        # the candidate container before returning the recovered IFC.
        raw=worker.isolated_run(["/opt/ifc_worker/run_candidate.py"],
                                {"/input":inp,"/task":taskdir},candidate=True,wall_seconds=15)
        output=_recover_ifc(raw)
        need(digest(path.read_bytes())==sha and digest(source.read_bytes())==entry["source_sha256"],
             "Candidate artifacts changed")
        results={"I_NATIVE":grade(case,entry,source,output,root/"grade_native")|
                 {"execution":"PINNED_DOCKER_TRUSTED_CONTROL","script_sha256":sha,
                  "candidate_removed_before_grader":True,"candidate_prestart_inspected":True}}
        for arm in ("D_FULL","D_MANAGED"):
            output,subsha=xml_result(case,source,bundle,arm,root/(arm+".ifc"))
            results[arm]=grade(case,entry,source,output,root/("grade_"+arm))|{
                "execution":"TRUSTED_HOST_XML_COMPILER","submission_sha256":subsha}
        negative=grade(case,entry,source,source.read_bytes(),root/"grade_unchanged")
        need(negative["grade"]["status"]=="OWN_CRUD_NATIVE_REJECTED","Unchanged result accepted")
        import ifcopenshell
        f=ifcopenshell.open(str(root/"D_FULL.ifc"))
        f.by_type("IfcBuilding")[0].Name="Unrequested rename"
        bad=root/"collateral.ifc";f.write(str(bad))
        collateral=grade(case,entry,source,bad.read_bytes(),root/"grade_collateral")
        need(collateral["grade"]["status"]=="OWN_CRUD_NATIVE_REJECTED","Collateral edit accepted")
        need(digest(source.read_bytes())==entry["source_sha256"],"Source changed")
        return {"task_id":task,"source_sha256":entry["source_sha256"],"arms":results,
                "negative_unchanged":negative,"negative_collateral":collateral}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--write-report",action="store_true")
    args=ap.parse_args()
    rows={}
    for case in a.cases():
        task=case["id"]
        try:row=run_control(task,control_script(case),SCRIPT_SHA[task])
        except (ValueError,RuntimeError,OSError,KeyError) as exc:
            row={"task_id":task,"status":"BLOCKED_OR_REJECTED","reason":str(exc)[:250]}
        rows[task]=row
        print(task,json.dumps(row,sort_keys=True),flush=True)
    n=sum(x["grade"]["status"]=="OWN_CRUD_NATIVE_PASS" for row in rows.values() for x in row.get("arms",{}).values())
    neg=sum(row.get(k,{}).get("grade",{}).get("status")=="OWN_CRUD_NATIVE_REJECTED" for row in rows.values() for k in ("negative_unchanged","negative_collateral"))
    report={"status":"ALL_CONTROLS_PASS" if n==18 and neg==12 else "PARTIAL_OR_BLOCKED",
            "manifest_sha256":PIN,"grader_core_sha256":CORE_SHA,"image_id":worker.IMAGE_ID,
            "trusted_positive_pass":n,"trusted_positive_total":18,"negative_rejected":neg,"negative_total":12,
            "cases":rows,"provider_calls":0,"official_tasks_scored":0,
            "model_generated_code_authorized":False,"matched_execution_runtime":False,
            "shared_isolated_native_grader":True,"frozen_manifest_changed":False}
    if args.write_report:
        raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
        with REPORT.open("xb") as f:f.write(raw)
        print("REPORT_SHA256",digest(raw),flush=True)
    print("PASS",n,"/18 NEGATIVE_REJECTED",neg,"/12",flush=True)
    return 0 if n==18 and neg==12 else 2


if __name__=="__main__":raise SystemExit(main())
