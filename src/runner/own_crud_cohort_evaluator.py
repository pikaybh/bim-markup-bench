"""Independent native source-relative oracle for the fixed OWN wall CRUD cohort.

No markup/runtime compiler imports; only IFC source and result plus frozen
task parameters. Existing numeric STEP IDs are intentionally required for
surviving records in this small calibration (not a general IFC equivalence).
"""
from pathlib import Path
import json
import math
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.shape

from src.runner.own_common_evaluator import records,typed
from src.runner.one_shot_text_transport import need,digest
from tools.own_crud_cohort_candidate import CASES,MANIFEST,validate

PIN="22e77d8df7f9a83cbd2a9447fe04e0db1b664f28fcf207239b52a7625e5e1a7b"
TOL=1e-6

def normalized(f):
    result=records(f)
    # These IFC attributes are SETs, not ordered LISTs.
    sets={"IfcUnitAssignment":"Units","IfcRelContainedInSpatialStructure":"RelatedElements",
          "IfcRelAggregates":"RelatedObjects"}
    for i,(cls,attrs) in result.items():
        if cls in sets:
            result[i]=(cls,tuple((k,("tuple",tuple(sorted(v[1])))) if k==sets[cls] else (k,v)
                                 for k,v in attrs))
    return result

def replace_attr(rows,i,key,value):
    cls,attrs=rows[i]
    need(sum(n==key for n,_ in attrs)==1,"Missing native attribute")
    rows[i]=(cls,tuple((n,value if n==key else v) for n,v in attrs))

def refs(v):
    if isinstance(v,ifcopenshell.entity_instance):
        if v.id():yield v.id()
        else:
            for item in v:yield from refs(item)
    elif isinstance(v,tuple):
        for item in v:yield from refs(item)

def outgoing(f):
    return {e.id():set(j for value in e for j in refs(value)) for e in f}

def closure(graph,start):
    found=set(start);todo=list(start)
    while todo:
        for j in graph[todo.pop()]-found:
            found.add(j);todo.append(j)
    return found

def exclusive_removal(f,target,containment):
    graph=outgoing(f);tid=target.id();cid=containment.id()
    graph[cid].discard(tid)
    root_ids={e.id() for e in f.by_type("IfcRoot")}
    remove={tid}|(closure(graph,{tid})-root_ids)
    while True:
        keep={j for i in graph.keys()-remove for j in graph[i]&remove}
        need(tid not in keep,"Unexpected shared target reference")
        if not keep:break
        remove-=keep
    return remove

def one(items,label):
    need(len(items)==1,label)
    return items[0]

def depth_solid(wall):
    return one([x for r in wall.Representation.Representations for x in r.Items
                if x.is_a("IfcExtrudedAreaSolid")],"Expected one wall solid")

def containment(f):
    return one(f.by_type("IfcRelContainedInSpatialStructure"),"Expected one containment relation")

def geometry_box(wall,origin,length,height,thick):
    settings=ifcopenshell.geom.settings();settings.set(settings.USE_WORLD_COORDS,True)
    shape=ifcopenshell.geom.create_shape(settings,wall)
    v=shape.geometry.verts
    pts=[tuple(v[i:i+3]) for i in range(0,len(v),3)]
    need(bool(pts),"No native geometry")
    x,y,z=origin; maxima=(x+length,y+thick,z+height)
    corners={(a,b,c) for a in (x,maxima[0]) for b in (y,maxima[1]) for c in (z,maxima[2])}
    def near(a,b):return max(abs(x-y) for x,y in zip(a,b))<=TOL
    need(all(any(near(q,c) for c in corners) for q in pts) and
         all(any(near(q,c) for q in pts) for c in corners),"Wall is not the expected world box")
    need(abs(ifcopenshell.util.shape.get_volume(shape.geometry)-length*height*thick)<=TOL,
         "Wall volume mismatch")
    need(len(shape.geometry.faces)==36,"Expected twelve triangular faces")
    return True

def evaluate(task_id,source,result):
    manifest=MANIFEST.read_bytes()
    need(digest(manifest)==PIN,"Cohort pin mismatch")
    m=json.loads(manifest)
    entry=one([x for x in m["cases"] if x["task_id"]==task_id],"Unknown task")
    case=one([x for x in CASES if x["id"]==task_id],"Unknown task specification")
    need(digest(json.dumps(case,sort_keys=True).encode())==entry["case_spec_sha256"],"Task spec drift")
    for path in (source,result):
        need(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=256*1024,
             "Unsafe native evaluation file")
    need(digest(source.read_bytes())==entry["source_sha256"],"Source pin mismatch")
    a,b=ifcopenshell.open(str(source)),ifcopenshell.open(str(result))
    need(a.schema_identifier==b.schema_identifier=="IFC4X3_ADD2","Schema changed")
    validate(b)
    old,new=normalized(a),normalized(b)
    c=containment(a); cr=containment(b); cid=c.id()
    op=case["operation"]
    if op=="UPDATE_WALL_HEIGHT":
        w=one([x for x in a.by_type("IfcWall") if x.Name==case["target"]],"Target wall missing")
        solid=depth_solid(w)
        replace_attr(old,solid.id(),"Depth",typed(case["height"]))
        need(old==new,"Unrequested native record change")
        source_wall=one([x for x in case["walls"] if x[0]==case["target"]],"Target spec")
        geometry_box(b.by_guid(w.GlobalId),source_wall[1],source_wall[2],case["height"],source_wall[4])
    elif op=="DELETE_WALL":
        w=one([x for x in a.by_type("IfcWall") if x.Name==case["target"]],"Target wall missing")
        removed=exclusive_removal(a,w,c)
        replace_attr(old,cid,"RelatedElements",("tuple",tuple(sorted(typed(x) for x in c.RelatedElements if x!=w))))
        expected={i:r for i,r in old.items() if i not in removed}
        need(new==expected,"Unexpected deletion, retained exclusive resource, or other record change")
    elif op=="CREATE_WALL":
        new_ids=new.keys()-old.keys()
        need(old.keys()<=new.keys(),"Existing record removed")
        wall=one([e for e in b.by_type("IfcRoot") if e.id() in new_ids],"Exactly one new root required")
        need(wall.is_a()=="IfcWall" and wall.GlobalId not in {e.GlobalId for e in a.by_type("IfcRoot")},
             "Invalid new wall identity")
        replace_attr(old,cid,"RelatedElements",("tuple",tuple(sorted([typed(x) for x in c.RelatedElements]+[typed(wall)]))))
        need(all(new[i]==r for i,r in old.items()),"Unexpected existing record change")
        need(new_ids<=closure(outgoing(b),{wall.id()}),"Unrelated new resources")
        need(len(wall.Representation.Representations)==1 and depth_solid(wall).Depth==case["create"]["height"],
             "Unexpected wall representation")
        geometry_box(wall,**{"origin":case["create"]["origin"],"length":case["create"]["length"],
                    "height":case["create"]["height"],"thick":case["create"]["thickness"]})
    else:raise ValueError("Unknown operation")
    need(cr.id()==cid,"Containment identity changed")
    return {"status":"OWN_CRUD_NATIVE_PASS","task_id":task_id,"metric_origin":"surrogate",
            "source_entities":len(a.by_type("IfcRoot")),"source_native_records":len(records(a)),
            "result_native_records":len(records(b)),"untouched_records_exact":True,"official_score":None}

def main():
    import sys
    try:
        need(len(sys.argv)==4,"Task/source/result required")
        print(json.dumps(evaluate(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])),sort_keys=True))
        return 0
    except (ValueError,RuntimeError,OSError,IndexError,KeyError) as exc:
        print(json.dumps({"status":"OWN_CRUD_NATIVE_REJECTED","reason":str(exc)[:240]}))
        return 2
if __name__=="__main__":raise SystemExit(main())
