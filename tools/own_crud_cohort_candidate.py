"""Prospective new OWN wall-only cohort. No model calls or old corpus access.

Build three deterministic native sources with separate GUID families and
different dimensions/locations. Public prompts and source bundle contain
no reference outputs. Task specifications are frozen before calibration.
"""
from pathlib import Path
from hashlib import sha256
import json
import uuid

import ifcopenshell
import ifcopenshell.api
import ifcopenshell.api.aggregate
import ifcopenshell.api.context
import ifcopenshell.api.geometry
import ifcopenshell.api.project
import ifcopenshell.api.root
import ifcopenshell.api.spatial
import ifcopenshell.api.unit
import ifcopenshell.validate

from tools.generate_synthetic_ifc import place
from src.runner.compact_source_access_candidate import CompactSourceBundle
from src.runner.own_common_runner import packet,reference_counts,ARMS
from src.runner.one_shot_text_transport import need,digest

ROOT=Path(__file__).resolve().parents[1]
MANIFEST=ROOT/"configs/own_g3_wall_crud_cohort_candidate_v2.json"
NS=uuid.UUID("adb5aa7a-462a-4c32-909c-5f24caf5af7c")
CASES=(
    {"id":"OWN-CRUD-C-001","operation":"CREATE_WALL","label":"Annex",
     "walls":[("South Wall",(-2.,0.,0.),5.,2.8,.25),("East Partition",(1.,2.,0.),2.,2.5,.15)],
     "create":{"origin":(-1.,5.,0.),"length":3.5,"height":2.6,"thickness":.2},
     "instruction":"On Level 1 create exactly one freestanding straight wall from (-1, 5, 0) to (2.5, 5, 0) metres, 2.6 m high and 0.2 m thick, with thickness extending in positive Y. Preserve all existing objects, identities, geometry and relationships except the necessary containment membership."},
    {"id":"OWN-CRUD-U-001","operation":"UPDATE_WALL_HEIGHT","label":"Studio",
     "walls":[("West Screen",(2.,-3.,0.),4.5,2.4,.18),("Service Wall",(-1.,1.,0.),3.,3.1,.22)],
     "target":"West Screen","height":2.85,
     "instruction":"Change only West Screen height from 2.4 m to 2.85 m. Preserve every other native object, identity, attribute, geometry and relationship."},
    {"id":"OWN-CRUD-D-001","operation":"DELETE_WALL","label":"Workshop",
     "walls":[("Temporary Partition",(3.,2.,0.),2.75,2.2,.12),("Permanent Wall",(-4.,-1.,0.),6.,3.4,.3),("Storage Screen",(0.,-4.,0.),1.5,2.1,.16)],
     "target":"Temporary Partition",
     "instruction":"Delete only Temporary Partition and its exclusively owned geometry/placement resources. Remove its containment membership but preserve all other existing objects, identities, geometry and relationships."},
)
# All six permutations are intended for a future larger balanced design.
# Here one fixed permutation per case ensures each arm occupies each
# position once; operation and order remain confounded with one case each.
ORDERS=(("D_FULL","D_MANAGED","I_NATIVE"),
        ("D_MANAGED","I_NATIVE","D_FULL"),
        ("I_NATIVE","D_FULL","D_MANAGED"))

def guid(case,label):
    return ifcopenshell.guid.compress(uuid.uuid5(NS,case["id"]+"/"+label).hex)

def validate(f):
    logger=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(f,logger,express_rules=False)
    need(not logger.statements,"Native schema findings")

def build(case):
    f=ifcopenshell.api.project.create_file(version="IFC4X3")
    def root(cls,name):
        x=ifcopenshell.api.root.create_entity(f,ifc_class=cls,name=name)
        x.GlobalId=guid(case,name);return x
    project=root("IfcProject",case["label"]+" Project")
    units=[ifcopenshell.api.unit.add_si_unit(f,unit_type=x)
           for x in ("LENGTHUNIT","AREAUNIT","VOLUMEUNIT")]
    ifcopenshell.api.unit.assign_unit(f,units=units)
    top=ifcopenshell.api.context.add_context(f,context_type="Model")
    body=ifcopenshell.api.context.add_context(f,context_type="Model",context_identifier="Body",
                                               target_view="MODEL_VIEW",parent=top)
    site=root("IfcSite",case["label"]+" Site");building=root("IfcBuilding",case["label"]+" Building")
    level=root("IfcBuildingStorey","Level 1");level.Elevation=0.
    for parent,child in ((project,site),(site,building),(building,level)):
        ifcopenshell.api.aggregate.assign_object(f,products=[child],relating_object=parent)
    for name,origin,length,height,thick in case["walls"]:
        wall=root("IfcWall",name)
        rep=ifcopenshell.api.geometry.add_wall_representation(f,context=body,length=length,height=height,thickness=thick)
        ifcopenshell.api.geometry.assign_representation(f,product=wall,representation=rep)
        ifcopenshell.api.spatial.assign_container(f,products=[wall],relating_structure=level)
        place(f,wall,origin)
    # IFC SET order is semantically irrelevant but byte hashes require a
    # deterministic serialization. API assign_unit/containment use sets.
    for unit_assignment in f.by_type("IfcUnitAssignment"):
        unit_assignment.Units=tuple(sorted(unit_assignment.Units,key=lambda e:e.id()))
    for relation in f.by_type("IfcRelContainedInSpatialStructure"):
        relation.RelatedElements=tuple(sorted(relation.RelatedElements,key=lambda e:e.id()))
    for e in f.by_type("IfcRelationship"):
        e.GlobalId=guid(case,"relation/"+e.is_a()+"/"+str(e.id()))
    # Stable serialization; source bytes depend on pinned IFC library.
    f.header.file_name.name="input.ifc"
    f.header.file_name.time_stamp="2026-11-30T00:00:00"
    f.header.file_name.author=("OWN synthetic cohort",)
    f.header.file_name.organization=("bim-markup-bench",)
    validate(f)
    return f

def prepare(case,folder):
    path=folder/"input.ifc"
    need(not path.exists(),"Source must be fresh")
    build(case).write(str(path))
    sha=digest(path.read_bytes())
    public={"task_id":case["id"],"input_file":"input.ifc","instruction":case["instruction"]}
    return path,CompactSourceBundle(path,public,source_sha=sha)

def manifest(folder,tokenizer_python):
    entries=[];texts={}
    for case,order in zip(CASES,ORDERS):
        path=folder/case["id"];path.mkdir()
        source,b=prepare(case,path)
        for a in ARMS:
            texts[case["id"]+"/"+a]=packet(b,a)
        entries.append({"task_id":case["id"],"operation":case["operation"],
                        "source_family":case["label"],"source_sha256":b.source_sha,
                        "source_bytes":source.stat().st_size,"public_instruction":case["instruction"],
                        "case_spec_sha256":digest(json.dumps(case,sort_keys=True).encode()),
                        "arm_order":list(order),"status":"PROSPECTIVE_CALIBRATION_NOT_LLM_RUN"})
    counts=reference_counts(tokenizer_python,texts)
    for e in entries:
        e["arms"]={}
        for a in ARMS:
            row=counts["counts"][e["task_id"]+"/"+a]
            e["arms"][a]={"packet_sha256":row["sha256"],
                          "packet_bytes":row["utf8_bytes"],
                          "local_reference_input_tokens":{k:row[k] for k in counts["encoding_sha256"]}}
    return {"status":"PROSPECTIVE_OWN_WALL_ONLY_COHORT_NOT_PREREGISTERED",
            "task_count":len(entries),"arm_slots":len(entries)*3,"cases":entries,
            "source_generator":"tools/own_crud_cohort_candidate.py",
            "ifcopenshell_version":ifcopenshell.version,
            "tokenizer":{k:v for k,v in counts.items() if k!="counts"},
            "scope":"THREE_NEW_SYNTHETIC_WALL_ONLY_SCENES",
            "rights":"repository-authored synthetic sources; no third-party assets",
            "provider_calls":0,"approved_spend_usd":"0","official_tasks_scored":0,
            "live_launch_allowed":False,"general_worker_admission_implemented":False,
            "frozen_original_plan_changed":False}

def main():
    import argparse
    from tempfile import TemporaryDirectory
    parser=argparse.ArgumentParser()
    parser.add_argument("--tokenizer-python",required=True)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    with TemporaryDirectory() as t:
        result=manifest(Path(t),args.tokenizer_python)
    raw=(json.dumps(result,indent=2,sort_keys=True)+"\n").encode()
    if args.write:
        with MANIFEST.open("xb") as f:f.write(raw)
    else:need(MANIFEST.read_bytes()==raw,"Prospective cohort drift")
    print("MANIFEST_SHA256",digest(raw),flush=True)
    for case in result["cases"]:
        print(case["task_id"],case["source_sha256"],case["source_bytes"],
              {a:r["local_reference_input_tokens"] for a,r in case["arms"].items()},flush=True)
if __name__=="__main__":main()
