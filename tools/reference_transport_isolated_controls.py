"""Pinned 12-source factorial developer controls; no model-generated code.
Both literal transports validated, one IFC output per byte-identical state.
Reuse the existing inspected worker and unchanged native evaluator.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json
from lxml import etree
from tools import reference_transport_factorial as f
from tools import reference_transport_admission as admission
from tools import exact_text_replacement_candidate as exact
from tools import creation_guidance_isolated_controls as previous
from tools.calibrate_own_crud_cohort import envelope,xml
from tools.own_crud_cohort_candidate import guid
from tests.test_object_graph_crud_controls import authored_wall
from src.runner.one_shot_text_transport import need,digest
from src.runner.generated_candidate import _recover_ifc
from src.imperative_control.tool_policy import preflight_generated_python
from src.direct_markup.document_edit_candidate import editable_document
from src.runtime.managed_projected_state import Q as MQ

PIN="ad484d3b872fe3a1ff77696fb9356a1f1b5caffac357ca805c9433d8daad368f"
REPORT=f.f.ROOT/"reports/g3_reference_transport_isolated_controls_20261201.json"
SCRIPT_SHA={
"OWN-REF-TRANS-001":"b7296b0d667f169695b0b437537be19a5042658026e62afc0c4bfbd871cb1be2",
"OWN-REF-TRANS-002":"02e92df31ac4fb14d74c42ea03e8a8aedd6a9f5fedc3e643676b1bd389ff2984",
"OWN-REF-TRANS-003":"ce11645d2651e4eb6fe5e6264551ea7ab9d4d7eda99af07e06fc7cbb2ca70385",
"OWN-REF-TRANS-004":"4ed1671e882a30f248a267dbbe82e57c2789d01e84ecc4da903115e3ddee27a8",
"OWN-REF-TRANS-005":"8233033c21c345d059051d2760973a9703ba242f76ad8ec19cbf0e4e914c5293",
"OWN-REF-TRANS-006":"7e842b2f21d324b6705868af2e74b91e4607b87c0796d311ecac0ed8a882757c",
"OWN-REF-TRANS-007":"4f18e6dea6062cb25552c7f4d09f6310d79d87944bead2d30a568d025ff57fbd",
"OWN-REF-TRANS-008":"a716aa0f3d5b037c19a241ed9ae826acc7b11dc0a593f7cbadb3bc66c1b29740",
"OWN-REF-TRANS-009":"d6342375939c7ecc7d86968c08b75655784da3c399142473aa5fd0c813756f5c",
"OWN-REF-TRANS-010":"91b9917464492cc8d79adf7b17473ff59f1cdd2e7da582e09dfc272e4d7bd8ca",
"OWN-REF-TRANS-011":"133bd5318156f581a6834ee167e3db46d7211924e02ea920dca1935357b90ede",
"OWN-REF-TRANS-012":"b7193d3ec9b1bbbe316e1a24be819c79c4652f95f5028301815ba8c7890756c6",
}

def bind(task,script):
    need(digest(f.MANIFEST.read_bytes())==PIN and
         digest(previous.worker.CORE.read_bytes())==previous.CORE_SHA,"Manifest or grader drift")
    cases={c["id"]:c for c in f.cases()}
    need(task in cases and task in SCRIPT_SHA,"Unapproved control task")
    case=cases[task]
    entry=next(e for e in json.loads(f.MANIFEST.read_bytes())["cases"] if e["task_id"]==task)
    need(digest(json.dumps(case,sort_keys=True).encode())==entry["case_spec_sha256"],"Case drift")
    need(type(script) is bytes and script==previous.control_script(case) and
         digest(script)==SCRIPT_SHA[task],"Exact trusted script required")
    preflight_generated_python(script)
    return case,entry

def final_xml(case,arm,base):
    if arm=="D_FULL":
        raw,_=authored_wall(base,guid(case,"new-wall"),**case["create"])
    else:
        root=etree.fromstring(base);els=root.find(MQ+"Elements")
        x,y,z=case["create"]["origin"]
        etree.SubElement(els,MQ+"Wall",id="new_wall",level=els[0].get("level"),
            x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),
            y2=str(y),z2=str(z),height=str(case["create"]["height"]),
            thickness=str(case["create"]["thickness"]))
        raw=xml(root)
    return editable_document(arm,raw)

def admit_pair(case,entry,source,bundle,arm,final):
    base=bundle.base(arm)
    need(all(r["base_sha256"]==digest(base) for cell,r in entry["cells"].items()
             if cell.endswith("/"+arm)),"Frozen base mismatch")
    sessions={}
    receipts={}
    for t in ("line","exact"):
        session=(admission.native_session(t) if arm=="I_NATIVE" else
                 admission.FactorialDocument(arm,source,source_sha=bundle.source_sha,transport=t))
        raw=envelope(arm,base,final) if t=="line" else exact.envelope_for_control(arm,base,final)
        rec=session.submit(raw)
        need(rec.final_bytes==final and rec.submission_sha256==digest(raw) and
             rec.final_sha256==digest(final),"Transport receipt mismatch")
        sessions[t]=session
        receipts[t]={"submission_sha256":rec.submission_sha256,"submission_bytes":len(raw),
                     "final_sha256":rec.final_sha256}
    return sessions,receipts

def run_control(task,script):
    case,entry=bind(task,script)
    previous.check_worker()
    with TemporaryDirectory(prefix="own-factorial-control-") as t:
        root=Path(t);inp=root/"input";inp.mkdir()
        source,bundle=f.prev.prepare(case,inp)
        need(bundle.source_sha==entry["source_sha256"]==digest(source.read_bytes()),"Source drift")
        need(list(inp.iterdir())==[source],"Unexpected input mount content")
        sessions,receipts=admit_pair(case,entry,source,bundle,"I_NATIVE",script)
        taskdir=root/"task";taskdir.mkdir();path=taskdir/"solution.py";path.write_bytes(script)
        raw=previous.worker.isolated_run(["/opt/ifc_worker/run_candidate.py"],
            {"/input":inp,"/task":taskdir},candidate=True,wall_seconds=15)
        output=_recover_ifc(raw)
        need(digest(path.read_bytes())==SCRIPT_SHA[task],"Script changed")
        results={"I_NATIVE":previous.grade(case,entry,source,output,root/"grade_native")|
                 {"transport_receipts":receipts,"trusted_script_sha256":SCRIPT_SHA[task],
                  "execution":"PINNED_DOCKER_TRUSTED_CONTROL","candidate_removed_before_grader":True}}
        for arm in ("D_FULL","D_MANAGED"):
            final=final_xml(case,arm,bundle.base(arm))
            sessions,receipts=admit_pair(case,entry,source,bundle,arm,final)
            dest=root/(arm+".ifc")
            # Compile actual accepted exact-text session, not a rewritten line envelope.
            sessions["exact"].compile_accepted(dest)
            results[arm]=previous.grade(case,entry,source,dest.read_bytes(),root/("grade_"+arm))|{
                "transport_receipts":receipts,"execution":"TRUSTED_HOST_EXACT_DOCUMENT_COMPILER"}
        unchanged=previous.grade(case,entry,source,source.read_bytes(),root/"grade_unchanged")
        import ifcopenshell
        model=ifcopenshell.open(str(root/"D_FULL.ifc"))
        model.by_type("IfcBuilding")[0].Name="Unrequested rename"
        bad=root/"collateral.ifc";model.write(str(bad))
        collateral=previous.grade(case,entry,source,bad.read_bytes(),root/"grade_collateral")
        need(digest(source.read_bytes())==entry["source_sha256"],"Source changed")
        return {"task_id":task,"source_sha256":entry["source_sha256"],"arms":results,
                "negative_unchanged":unchanged,"negative_collateral":collateral}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--write-report",action="store_true")
    args=ap.parse_args()
    if args.write_report:need(not REPORT.exists(),"Existing report")
    rows={}
    for case in f.cases():
        task=case["id"]
        try:row=run_control(task,previous.control_script(case))
        except (ValueError,RuntimeError,OSError,KeyError) as exc:
            row={"task_id":task,"status":"BLOCKED_OR_REJECTED","reason":str(exc)[:250]}
        rows[task]=row
        print(task,json.dumps(row,sort_keys=True),flush=True)
    n=sum(v["grade"]["status"]=="OWN_CRUD_NATIVE_PASS" for row in rows.values() for v in row.get("arms",{}).values())
    neg=sum(row.get(k,{}).get("grade",{}).get("status")=="OWN_CRUD_NATIVE_REJECTED" for row in rows.values() for k in ("negative_unchanged","negative_collateral"))
    admitted=sum(len(v["transport_receipts"]) for row in rows.values() for v in row.get("arms",{}).values())
    ok=n==36 and neg==24 and admitted==72
    report={"status":"ALL_CONTROLS_PASS" if ok else "PARTIAL_OR_BLOCKED","manifest_sha256":PIN,
        "grader_core_sha256":previous.CORE_SHA,"worker_image_id":previous.worker.IMAGE_ID,
        "positive_pass":n,"positive_total":36,"negative_rejected":neg,"negative_total":24,
        "transport_admissions":admitted,"transport_admissions_total":72,"cases":rows,
        "provider_calls":0,"official_tasks_scored":0,"model_generated_code_authorized":False,
        "shared_isolated_native_grader":True,"matched_execution_runtime":False,
        "one_ifc_output_per_identical_state":True}
    if args.write_report:
        raw=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()
        with REPORT.open("xb") as h:h.write(raw)
        print("REPORT_SHA256",digest(raw),flush=True)
    print("PASS",n,"/36 NEGATIVE",neg,"/24 ADMISSIONS",admitted,"/72",flush=True)
    return 0 if ok else 2
if __name__=="__main__":raise SystemExit(main())
