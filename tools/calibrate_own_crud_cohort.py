"""Offline developer controls for the prospectively pinned new cohort.

No paid inference, no candidate Python execution, no changes to worker
admission. The trusted native reference is a local oracle control only.
"""
import difflib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import uuid

import ifcopenshell
from lxml import etree

from tools.own_crud_cohort_candidate import CASES,MANIFEST,prepare
from src.runner.own_crud_cohort_evaluator import PIN
from src.runner.one_shot_text_transport import FILES,digest,need,_lines
from src.runner.matched_source_access_candidate import render
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument,editable_document
from src.runtime import standalone_object_graph as o,standalone_ifc_graph as g
from src.runtime.managed_projected_state import Q as MQ
from tests.test_object_graph_crud_controls import authored_wall
from tests.oracles.python.independent_ifc_oracle import manual_ifc_reference

ROOT=Path(__file__).resolve().parents[1]

def xml(root):
    return etree.tostring(root,encoding="utf-8",xml_declaration=True)

def delete_xml(raw,guid):
    root=etree.fromstring(o.expand_object_graph(raw))
    rows={int(n.get("id")):n for n in root}
    target=next(i for i,n in rows.items() if n.get("GlobalId")=="s:"+guid)
    relation=next(n for n in root if n.tag==o.Q+"IfcRelContainedInSpatialStructure")
    rel=json.loads(relation.get("RelatedElements"))
    relation.set("RelatedElements",json.dumps([x for x in rel if x!="#"+str(target)],separators=(",",":")))
    edges={i:{j for k,v in n.attrib.items() if k!="id" for j in o._refs(g._read_compact_value(v),[0])} for i,n in rows.items()}
    # Only explicitly selected wall and its non-root dependencies.
    remove={target};todo=[target]
    while todo:
        for j in edges[todo.pop()]-remove:
            if rows[j].get("GlobalId") is None:
                remove.add(j);todo.append(j)
    while True:
        shared={j for i in rows.keys()-remove for j in edges[i]&remove}
        need(target not in shared,"Unexpected shared target")
        if not shared:break
        remove-=shared
    for i in remove:root.remove(rows[i])
    return o.lift_object_graph(xml(root))

def envelope(arm,base,final):
    a,b=_lines(base),_lines(final)
    edits=[{"start":i,"end":j,"text":"".join(b[k:l])}
           for op,i,j,k,l in difflib.SequenceMatcher(a=a,b=b,autojunk=False).get_opcodes() if op!="equal"]
    return render({"filename":FILES[arm],"base_sha256":digest(base),"edits":edits}).encode()

def evaluate(task,source,path):
    proc=subprocess.run([sys.executable,"-m","src.runner.own_crud_cohort_evaluator",
                         task,str(source),str(path)],cwd=ROOT,capture_output=True,timeout=25)
    need(bool(proc.stdout),"Evaluator returned no result")
    row=json.loads(proc.stdout)
    need(proc.returncode in (0,2),"Unexpected evaluator exit")
    return row

def controls(case,source,b,folder):
    f=ifcopenshell.open(str(source))
    target=next((x for x in f.by_type("IfcWall") if x.Name==case.get("target")),None)
    op=case["operation"]
    new_id="new_wall"
    guid=ifcopenshell.guid.compress(uuid.uuid5(uuid.UUID("9218e3de-9b55-4960-b9b0-e4dddf796ebd"),
              f"bim-markup-v0.1:{b.source_sha}:IfcWall:{new_id}").hex)
    out={}
    for arm in ("D_FULL","D_MANAGED"):
        session=OfflineDeclarativeDocument(arm,source,source_sha=b.source_sha)
        need(session.base==b.base(arm),"Observation mismatch")
        root=etree.fromstring(session.base)
        if arm=="D_FULL":
            if op=="CREATE_WALL":
                raw,_=authored_wall(session.base,guid,**case["create"])
            elif op=="DELETE_WALL":
                raw=delete_xml(session.base,target.GlobalId)
            else:
                node=next(n for n in root[0] if n.get("GlobalId")=="s:"+target.GlobalId)
                node.set("extrusionDepth",repr(case["height"]))
                raw=xml(root)
        else:
            elements=root.find(MQ+"Elements")
            if op=="CREATE_WALL":
                x,y,z=case["create"]["origin"]
                etree.SubElement(elements,MQ+"Wall",id=new_id,level=elements[0].get("level"),
                        x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),
                        y2=str(y),z2=str(z),height=str(case["create"]["height"]),
                        thickness=str(case["create"]["thickness"]))
            else:
                node=next(n for n in elements if n.get("ifcGuid")==target.GlobalId)
                if op=="DELETE_WALL":elements.remove(node)
                else:node.set("height",str(case["height"]))
            raw=xml(root)
        final=editable_document(arm,raw)
        submission=envelope(arm,session.base,final)
        path=folder/(arm+".ifc")
        try:
            receipt=session.submit(submission)
            need(receipt.final_bytes==final,"Control edit transport mismatch")
            session.compile_accepted(path)
            grade=evaluate(case["id"],source,path)
            out[arm]={"status":grade["status"],"grade":grade,
                      "submission_bytes":len(submission),"submission_sha256":digest(submission),
                      "result_sha256":digest(path.read_bytes())}
        except (ValueError,RuntimeError,OSError) as exc:
            out[arm]={"status":"CONTROL_BLOCKED_OR_REJECTED","reason":str(exc)[:300]}
    # Independent trusted reference, not model code and not a sandbox trial.
    path=folder/"I_NATIVE.ifc"
    kw={}
    if op=="CREATE_WALL":
        x,y,z=case["create"]["origin"];kw=dict(new_guid=guid,
            storey_guid=f.by_type("IfcBuildingStorey")[0].GlobalId,
            start=(x,y,z),end=(x+case["create"]["length"],y,z),
            height=case["create"]["height"],thickness=case["create"]["thickness"])
    elif op=="UPDATE_WALL_HEIGHT":kw=dict(target_guid=target.GlobalId,height=case["height"])
    else:kw=dict(target_guid=target.GlobalId)
    manual_ifc_reference(source,path,op,**kw)
    grade=evaluate(case["id"],source,path)
    out["I_NATIVE"]={"status":grade["status"],"grade":grade,
                     "execution":"TRUSTED_DEVELOPER_NATIVE_REFERENCE_HOST_ONLY",
                     "result_sha256":digest(path.read_bytes())}
    # Negative controls on independent native output: unchanged source and
    # valid, unrelated attribute change must not be accepted.
    bad=folder/"collateral.ifc"
    m=ifcopenshell.open(str(path));m.by_type("IfcBuilding")[0].Name="Unrequested rename"
    m.write(str(bad))
    unchanged=evaluate(case["id"],source,source)
    collateral=evaluate(case["id"],source,bad)
    need(unchanged["status"]=="OWN_CRUD_NATIVE_REJECTED" and collateral["status"]=="OWN_CRUD_NATIVE_REJECTED",
         "Independent negative control accepted")
    need(digest(source.read_bytes())==b.source_sha,"Source changed")
    return {"arms":out,"negative_unchanged":unchanged,"negative_collateral":collateral}

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--write-report",action="store_true")
    args=parser.parse_args()
    raw=MANIFEST.read_bytes();need(digest(raw)==PIN,"Frozen cohort mismatch")
    m=json.loads(raw)
    rows={}
    with TemporaryDirectory() as t:
        for case,entry in zip(CASES,m["cases"]):
            folder=Path(t)/case["id"];folder.mkdir()
            source,b=prepare(case,folder)
            need(b.source_sha==entry["source_sha256"],"Generated source drift")
            row=controls(case,source,b,folder);rows[case["id"]]=row
            print(case["id"],json.dumps(row,ensure_ascii=False),flush=True)
    passed=sum(x["status"]=="OWN_CRUD_NATIVE_PASS" for row in rows.values() for x in row["arms"].values())
    report={"manifest_sha256":PIN,"status":"ALL_CONTROL_PASS" if passed==9 else "PARTIAL_OR_BLOCKED",
            "developer_control_pass":passed,"developer_control_slots":9,"cases":rows,
            "provider_calls":0,"official_tasks_scored":0,"model_generated_python_executed":False,
            "general_worker_admission":False,"native_reference_host_only":True,
            "frozen_original_plan_changed":False}
    if args.write_report:
        target=ROOT/"reports/g3_own_wall_crud_candidate_controls_20261130.json"
        body=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
        with target.open("xb") as f:f.write(body)
        print("REPORT_SHA256",digest(body))
    print("CONTROL_PASS",passed,"/9",flush=True)
    return 0 if passed==9 else 2

if __name__=="__main__":raise SystemExit(main())
