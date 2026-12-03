"""Source-free API inventory from the pinned native worker. No model/GT data."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.creation_guidance_isolated_controls import check_worker,worker
from src.runner.one_shot_text_transport import digest,need

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"reports/external_python_api_v1_20261201.json"
REFERENCE=ROOT/"spec/external_python_authoring_reference_v1.md"
PROBE="""import sys,inspect,importlib,json
import ifcopenshell,numpy
names=('root.create_entity','root.remove_product','geometry.add_wall_representation','geometry.add_slab_representation','geometry.add_profile_representation','geometry.add_door_representation','geometry.add_window_representation','geometry.assign_representation','geometry.edit_object_placement','geometry.remove_representation','geometry.unassign_representation','profile.add_parameterized_profile','profile.add_arbitrary_profile','spatial.assign_container','aggregate.assign_object','feature.add_feature','feature.add_filling','feature.remove_feature','feature.remove_filling','pset.add_pset','pset.edit_pset','pset.add_qto','pset.edit_qto','void.add_opening')
result={}
for name in names:
    module,func=name.split('.')
    try:
        f=getattr(importlib.import_module('ifcopenshell.api.'+module),func)
        sig=inspect.signature(f)
        result[name]={'status':'PRESENT','signature':str(sig),
          'parameters':[{'name':p.name,'kind':p.kind.name,'required':p.default is inspect.Parameter.empty} for p in sig.parameters.values()]}
    except (ImportError,AttributeError) as e:result[name]={'status':'ABSENT','error':type(e).__name__}
schemas={}
for schema in ('IFC4X3','IFC4X3_ADD2'):
    f=ifcopenshell.file(schema=schema)
    e=f.create_entity('IfcSpace')
    schemas[schema]={k:hasattr(e,k) for k in ('Decomposes','IsDecomposedBy','ContainsElements','ContainedInStructure','BoundedBy','IsTypedBy','IsDefinedBy')}
# Generic schema/API micro-control, not an editing task solution.
f=ifcopenshell.file(schema='IFC4X3_ADD2')
from ifcopenshell.api import root,profile,aggregate,feature
p=profile.add_parameterized_profile(f,ifc_class='IfcRectangleProfileDef')
p.XDim=1.25;p.YDim=0.5
s=root.create_entity(f,ifc_class='IfcBuildingStorey')
room=root.create_entity(f,ifc_class='IfcSpace')
aggregate.assign_object(f,products=[room],relating_object=s)
wall=root.create_entity(f,ifc_class='IfcWall')
opening=root.create_entity(f,ifc_class='IfcOpeningElement')
door=root.create_entity(f,ifc_class='IfcDoor')
feature.add_feature(f,feature=opening,element=wall)
feature.add_filling(f,opening=opening,element=door)
assert p.XDim==1.25 and p.YDim==0.5
assert room.Decomposes[0].RelatingObject==s
assert opening.VoidsElements[0].RelatingBuildingElement==wall and door.FillsVoids[0].RelatingOpeningElement==opening
print(json.dumps({'python':sys.version.split()[0],'ifcopenshell':ifcopenshell.version,'numpy':numpy.__version__,'api':result,'space_attributes':schemas,'generic_api_micro_controls':{'profile_dimensions':True,'space_aggregation':True,'feature_and_filling':True}},sort_keys=True))
"""
def run():
    check_worker()
    with TemporaryDirectory(prefix="external-api-inventory-") as t:
        p=Path(t);(p/"probe.py").write_bytes(PROBE.encode())
        r=json.loads(worker.isolated_run(["/probe/probe.py"],{"/probe":p},candidate=False,wall_seconds=15))
    need(r["ifcopenshell"]=="0.8.4.post1" and r["api"]["void.add_opening"]["status"]=="ABSENT","Unexpected worker API version")
    need(all(r["generic_api_micro_controls"].values()),"API micro-control failed")
    return {"status":"PINNED_WORKER_API_INVENTORY","image_id":worker.IMAGE_ID,"probe_sha256":digest(PROBE.encode()),
        **r,"source_ifc_mounted":False,"ground_truth_mounted":False,"provider_calls":0,"model_candidate_executed":False}
def render(r):
    lines=["# External Python authoring reference v1 (prospective)",
        "", "Use only for I_NATIVE. Native runtime: Python "+r["python"]+", IfcOpenShell "+r["ifcopenshell"]+", NumPy "+r["numpy"]+".",
        "Write solution.py from the supplied task and source observations. Read /input/input.ifc; write /output/result.ifc.",
        "Preserve unrelated geometry, IFC identities and relationships. Use valid unique GlobalIds for new roots.",
        "Match source schema and project units; geometry API dimensions and placement with is_si=True use SI metres, while direct IFC attributes use native project units.",
        "Use the original Body context and storey. Do not assume geometry or metadata that the source does not establish.",
        "", "## Verified callable API signatures (annotations omitted)", ""]
    for name,x in sorted(r["api"].items()):
        if x["status"]!="PRESENT":continue
        params=[];kw=False
        for p in x["parameters"]:
            if p["kind"]=="KEYWORD_ONLY" and not kw:params.append("*");kw=True
            params.append(p["name"]+("" if p["required"] else "=optional"))
        lines.append("- ifcopenshell.api."+name+"("+", ".join(params)+")")
    lines+=["","=optional denotes an installed default; it is not a literal argument. Import the corresponding API module explicitly.",
       "", "## Schema and call constraints",
       "- profile.add_parameterized_profile(f, ifc_class='IfcRectangleProfileDef') creates a profile; set XDim/YDim on the returned entity in project units. It has no profile or XDim keyword.",
       "- Opening/void relationships use ifcopenshell.api.feature.add_feature(f, feature=opening, element=host); filling uses feature.add_filling(f, opening=opening, element=door_or_window). There is no ifcopenshell.api.void module in this worker.",
       "- IfcSpace has Decomposes (aggregation into storey), IsDecomposedBy, ContainsElements (products in the space), BoundedBy, IsDefinedBy and IsTypedBy. It does not have ContainedInStructure in either IFC4X3 or IFC4X3_ADD2. Use aggregate.assign_object for spatial decomposition and spatial.assign_container for contained physical products.",
       "- A change of geometry may require related opening, boundary, placement, type or quantity reconciliation. Do not silently remove or edit unrelated records.",
       "", "## Execution policy",
       "- Allowed import roots: ifcopenshell, math, numpy. No OS, sys, pathlib, arbitrary file access, shell, network, dynamic execution/import, private introspection or dynamic attribute access.",
       "- getattr/hasattr are allowed only as direct calls with a literal attribute on the preflight allowlist. Prefer direct typed attribute access. Allowed literal names: "+", ".join(sorted(__import__("src.imperative_control.tool_policy",fromlist=["IFC_REFLECTION_ATTRS"]).IFC_REFLECTION_ATTRS))+".",
       "- The static check is not an execution sandbox; the pinned isolated worker, review and fixed paths are mandatory. API existence is not proof of task feasibility.",
       "- Return only a valid STEP IFC at the result path. Current worker returns at most 256 KiB (262144 bytes); wall limit 15 seconds, no retries. The future protocol must bind its exact exporter cap.",
       "", "This is a version-pinned API reference, not a reference answer or an editing helper. No benchmark task ID, target geometry or output solution is supplied.", ""]
    return "\n".join(lines).encode()
if __name__=="__main__":
    r=run();raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
    for p,b in ((REPORT,raw),(REFERENCE,render(r))):
        with p.open("xb") as f:f.write(b)
        print(p.name,digest(b),flush=True)
    print("API_PRESENT",sum(x["status"]=="PRESENT" for x in r["api"].values()),"MICRO_CONTROLS",r["generic_api_micro_controls"],flush=True)
