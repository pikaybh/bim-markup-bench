"""Source-only developer control on an original BIM-Edit pilot row.
No LLM, no external provider, no candidate repairs. Scoring is independent,
not the unpublished official executable. Do not treat this as a model trial.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import ifcopenshell
import ifcopenshell.api.root
import ifcopenshell.api.geometry
import ifcopenshell.api.spatial
import numpy as np
from lxml import etree
from src.data.bim_edit import read_tasks,repo_asset_path
from src.direct_markup.document_edit_candidate import editable_document
from src.runner.one_shot_text_transport import digest,need
from src.runtime.managed_projected_state import Q
from tools.reference_transport_admission import FactorialDocument
from tools.exact_text_replacement_candidate import envelope_for_control

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"reports/bim_edit_original_pilot_managed_native_control_20261201.json"
TASK="WAL-CRE-SPA-A-003"
SOURCE_SHA="e90e635629a85cf1942163db0f647a49edc6d24631ba72ec79a0381c9145a0de"
# Frozen from public prompt and original source only, BEFORE reference scoring.
# Looking east from the named room, right is -Y; use lower door edge.
# Interpret the offset as the wall's lower-Y face, extend between inner faces.
SPEC={"x1":0.175,"y1":5.23275,"z1":0.0,"x2":4.625,"y2":5.23275,"z2":0.0,
      "height":2.8,"thickness":0.175}
STOREY="2JF4e6axWHqu3u0C1FZlmi"

def run():
    tasks=read_tasks(ROOT/"data/tasks.jsonl")
    pilot=json.loads((ROOT/"manifests/pilot_36_candidate_v0.json").read_bytes())
    roster={t["task_id"] for t in pilot["tasks"]}
    candidates=[]
    for t in tasks:
        if t["task_id"] not in roster:continue
        path=ROOT/"data/ifc"/repo_asset_path(t["input_ifc"])
        if path.is_file():candidates.append((path.stat().st_size,t["task_id"],path))
    _,tid,src=min(candidates)
    need(tid==TASK and digest(src.read_bytes())==SOURCE_SHA,"External input or fixed selection changed")
    row=next(t for t in tasks if t["task_id"]==TASK)
    # Authors' source and public prompt only. Reference fields are used below,
    # after both independent native candidates have been frozen.
    public={k:row[k] for k in ("task_id","prompt","operation","category")}
    print("EXTERNAL_SOURCE",TASK,"sha",SOURCE_SHA,flush=True)
    with TemporaryDirectory(prefix="external-original-pair-") as tmp:
        root=Path(tmp)
        paths={}
        attempts={}
        # Imperative control, fresh original IFC, no XML-derived candidate.
        out=root/"native.ifc"
        try:
            f=ifcopenshell.open(str(src))
            storey=f.by_guid(STOREY)
            body=next(c for c in f.by_type("IfcGeometricRepresentationSubContext")
                      if c.ContextIdentifier=="Body" and c.TargetView=="MODEL_VIEW")
            w=ifcopenshell.api.root.create_entity(f,ifc_class="IfcWall",name="New wall")
            rep=ifcopenshell.api.geometry.add_wall_representation(f,context=body,
                    length=SPEC["x2"]-SPEC["x1"],height=SPEC["height"],thickness=SPEC["thickness"])
            ifcopenshell.api.geometry.assign_representation(f,product=w,representation=rep)
            mat=np.eye(4);mat[:3,3]=[SPEC["x1"],SPEC["y1"],SPEC["z1"]]
            ifcopenshell.api.geometry.edit_object_placement(f,product=w,matrix=mat)
            ifcopenshell.api.spatial.assign_container(f,products=[w],relating_structure=storey)
            f.write(str(out))
            paths["I_NATIVE"]=out
            attempts["I_NATIVE"]={"status":"NATIVE_WRITTEN","sha256":digest(out.read_bytes())}
        except (ValueError,RuntimeError,OSError,KeyError,StopIteration) as e:
            attempts["I_NATIVE"]={"status":"AUTHORING_BLOCKED","reason":str(e)[:240]}
        # Direct declarative state, separate original source, no Python edits
        # by the authoring arm and no reuse of the imperative candidate.
        try:
            doc=FactorialDocument("D_MANAGED",src,source_sha=SOURCE_SHA,transport="exact")
            r=etree.fromstring(doc.base)
            els=r.find(Q+"Elements")
            a=next(x for x in els if x.get("ifcGuid")=="0okaGdY4n1xulccRQajmzO")
            b=next(x for x in els if x.get("ifcGuid")=="0okaGdY4n1xulccRQajmzQ")
            need(a.get("level")==b.get("level"),"Public anchor levels differ")
            etree.SubElement(els,Q+"Wall",id="new_external_wall",level=a.get("level"),
                             **{k:str(v) for k,v in SPEC.items()})
            final=editable_document("D_MANAGED",etree.tostring(r,encoding="utf8",xml_declaration=True))
            env=envelope_for_control("D_MANAGED",doc.base,final)
            accepted=doc.submit(env)
            need(accepted.final_bytes==final,"Submission drift")
            dest=root/"managed.ifc";doc.compile_accepted(dest)
            paths["D_MANAGED"]=dest
            attempts["D_MANAGED"]={"status":"NATIVE_WRITTEN","sha256":digest(dest.read_bytes()),
                "submission_sha256":digest(env),"final_xml_sha256":digest(final)}
        except (ValueError,RuntimeError,OSError,KeyError,StopIteration) as e:
            attempts["D_MANAGED"]={"status":"AUTHORING_BLOCKED","reason":str(e)[:240]}
        print("FROZEN_CANDIDATES",json.dumps(attempts,sort_keys=True),flush=True)
        need(digest(src.read_bytes())==SOURCE_SHA,"Original source changed")
        # Grader-only scope: no target data returned to authoring functions;
        # no candidate editing permitted after this boundary.
        from src.evaluation.bim_edit_scorer import score_ifc_result,GraderTask
        gt=ROOT/"data/ifc"/repo_asset_path(row["ground_truth_ifc"])
        gtsha=digest(gt.read_bytes())
        gtask=GraderTask(TASK,row["operation"],row["target"]["entity_type"],tuple(row["target"]["guids"]))
        scores={}
        for name,p in list(paths.items())+[("UNCHANGED_CONTROL",src),("REFERENCE_SELF_CONTROL",gt)]:
            try:
                z=score_ifc_result(source_ifc=src,ground_truth_ifc=gt,result_ifc=p,task=gtask)
                scores[name]={k:z.get(k) for k in ("status","metric_origin","geometry","semantics","topology","final_score","strict_pass","failure_codes","source_ifc_sha256","ground_truth_ifc_sha256","result_ifc_sha256")}
            except (ValueError,RuntimeError,OSError,KeyError) as ex:
                scores[name]={"status":"GRADER_ERROR","reason":str(ex)[:240]}
            print("EXTERNAL_GRADE",name,json.dumps(scores[name],sort_keys=True),flush=True)
        need(digest(src.read_bytes())==SOURCE_SHA and digest(gt.read_bytes())==gtsha,"Source or reference changed")
        for name,p in paths.items():need(digest(p.read_bytes())==attempts[name]["sha256"],"Candidate changed")
        return {"status":"ORIGINAL_EXTERNAL_DEVELOPER_CONTROL","task_id":TASK,"selected_by":"smallest locally available input among fixed 36 candidate tasks; not a replacement cohort",
                "existing_pilot_tasks":len(roster),"cached_task_inputs":len(candidates),"source_sha256":SOURCE_SHA,
                "public_prompt_sha256":digest(public["prompt"].encode("utf8")),
                "gt_sha256":gtsha,"ifcopenshell_version":ifcopenshell.version,
                "authoring_assumption":"looking east, right is lower-Y door edge; offset applies to lower-Y wall face; span between inner faces",
                "candidate_attempts":attempts,"scores":scores,"metric_origin":"independent-reimplementation",
                "official_equivalence":False,"model_calls":0,"actual_model_tasks_scored":0,
                "no_candidate_repairs":True,"data_transferred_to_provider":False,
                "limitations":["one already public external task, developer control only","not a model trial or paper score","host runtime; no ground-truth leakage to authoring stage","public dataset level CC BY 4.0; separate provider transfer review remains"]}

if __name__=="__main__":
    need(not REPORT.exists(),"Existing report; no repeat")
    r=run()
    with REPORT.open("xb") as f:f.write((json.dumps(r,sort_keys=True,indent=2)+"\n").encode("utf8"))
    print("REPORT_SHA256",digest(REPORT.read_bytes()),flush=True)
