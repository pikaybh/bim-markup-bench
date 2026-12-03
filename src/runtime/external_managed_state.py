"""Prospective managed state extension: source-bound independent cuboids and hosted doors.

The existing XML grammar and binder remain the authoring interface. This is a
separate trusted compiler; historical trial entry points are unchanged.
"""
from pathlib import Path
import math,uuid
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.shape
import ifcopenshell.util.element
import numpy as np
from src.runtime import external_source_delta as audit,standalone_ifc_graph as g
from src.runtime.ifc_projection import project_ifc
from src.runtime.managed_projected_state import restore_projected_final_state
from src.runtime.xml_parser import parse_xml
from src.runtime.binder import bind_document
from src.runtime.semantic_graph import graph_diff
from src.runtime.space_partition_compiler import _canonical_native_graph
from src.runtime.transaction import stage_and_commit
from src.runtime.ifc_snapshot import snapshot_source

POLICY="external-managed-state-v1"
def canonical_graph(graph):
    products,edges=_canonical_native_graph(graph)
    refs={n.id:n.ifc_guid for n in graph.nodes}
    return ({guid:(kind,tuple((key,refs[val] if key in {"level","host","opening"} else val)
            for key,val in attrs)) for guid,(kind,attrs) in products.items()},edges)

class ManagedEditBlocked(ValueError):pass
def need(ok,msg):
    if not ok:raise ManagedEditBlocked(msg)
def nums(a,keys):
    vals=tuple(float(a[k]) for k in keys)
    need(all(math.isfinite(v) and abs(v)<=10000 for v in vals),"Unbounded geometry")
    return vals
def guid(sha,key):
    return ifcopenshell.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL,POLICY+":"+sha+":"+key).hex)
def body(m):
    cs=[x for x in m.by_type("IfcGeometricRepresentationSubContext") if x.ContextIdentifier=="Body" and x.TargetView=="MODEL_VIEW"]
    need(len(cs)==1,"Unique Body context required")
    return cs[0]
def point(m,xyz):return m.create_entity("IfcCartesianPoint",Coordinates=tuple(float(v) for v in xyz))
def axis(m,xyz,direction=(1.,0.,0.)):
    return m.create_entity("IfcAxis2Placement3D",Location=point(m,xyz),
        Axis=m.create_entity("IfcDirection",DirectionRatios=(0.,0.,1.)),
        RefDirection=m.create_entity("IfcDirection",DirectionRatios=tuple(float(v) for v in direction)))
def box(m,product,origin,direction,width,depth,height,ycenter):
    need(min(width,depth,height)>1e-6,"Degenerate box")
    product.ObjectPlacement=m.create_entity("IfcLocalPlacement",RelativePlacement=axis(m,origin,direction))
    profile=m.create_entity("IfcRectangleProfileDef",ProfileType="AREA",
        Position=m.create_entity("IfcAxis2Placement2D",Location=point(m,(width/2,ycenter))),XDim=width,YDim=depth)
    solid=m.create_entity("IfcExtrudedAreaSolid",SweptArea=profile,Position=axis(m,(0.,0.,0.)),
        ExtrudedDirection=m.create_entity("IfcDirection",DirectionRatios=(0.,0.,1.)),Depth=height)
    rep=m.create_entity("IfcShapeRepresentation",ContextOfItems=body(m),RepresentationIdentifier="Body",RepresentationType="SweptSolid",Items=(solid,))
    product.Representation=m.create_entity("IfcProductDefinitionShape",Representations=(rep,))
def mesh(m,product,uncut=False):
    s=ifcopenshell.geom.settings();s.set(s.USE_WORLD_COORDS,True)
    if uncut:s.set("disable-opening-subtractions",True)
    shape=ifcopenshell.geom.create_shape(s,product)
    v=np.asarray(shape.geometry.verts,dtype=float).reshape((-1,3))
    volume=abs(float(ifcopenshell.util.shape.get_volume(shape.geometry)))
    need(len(v)>=8 and np.isfinite(v).all() and math.isfinite(volume) and volume>0,"Invalid native mesh")
    return v,volume
def storey(m,node,byid):
    n=byid[dict(node.attributes)["level"]]
    need(n.kind=="Level" and n.provenance=="existing_source","Original storey required")
    e=m.by_guid(n.ifc_guid);need(e.is_a("IfcBuildingStorey"),"Wrong native storey")
    return e
def append_relation(m,level,product,sha,aggregate):
    cls="IfcRelAggregates" if aggregate else "IfcRelContainedInSpatialStructure"
    left="RelatingObject" if aggregate else "RelatingStructure"
    right="RelatedObjects" if aggregate else "RelatedElements"
    rows=[x for x in m.get_inverse(level) if x.is_a()==cls and getattr(x,left)==level]
    need(len(rows)<=1,"Ambiguous original spatial membership")
    if rows:
        r=rows[0];setattr(r,right,tuple(getattr(r,right))+(product,));return {r.id()}
    m.create_entity(cls,GlobalId=guid(sha,cls+":"+product.GlobalId),**{left:level,right:(product,)})
    return set()
def private_geometry(m,room):
    roots=[x for x in (room.Representation,room.ObjectPlacement) if x is not None]
    need(len(roots)==2,"Missing native geometry")
    # Only geometry-owned closure; shared context/placement ancestors stay intact.
    candidates={x.id() for r in roots for x in m.traverse(r)
                if not x.is_a("IfcGeometricRepresentationContext") and not x.is_a("IfcRoot")}
    # Exclude every record used outside the target closure (transitively).
    while True:
        shared={i for i in candidates if any(p.id()!=room.id() and p.id() not in candidates for p in m.get_inverse(m.by_id(i)))}
        if not shared:break
        candidates-=shared
    need(all(r.id() in candidates for r in roots),"Shared representation or placement")
    # Refuse geometry with external styling/children rather than dropping them.
    need(not any(p.is_a("IfcObjectPlacement") for p in m.get_inverse(room.ObjectPlacement)),"Dependent placement")
    return candidates
def remove_ids(m,ids):
    for i in sorted(ids,reverse=True):m.remove(m.by_id(i))
def room_membership(m,room):
    rows=list(m.get_inverse(room))
    need(len(rows)==1 and rows[0].is_a("IfcRelAggregates") and room in rows[0].RelatedObjects
         and rows[0].RelatingObject.is_a("IfcBuildingStorey"),"Space has dependencies outside independent cuboid contract")
    return rows[0]
def space_box(m,e,node):
    a=dict(node.attributes);x,y,z,w,d,h=nums(a,("x","y","z","width","depth","height"))
    box(m,e,(x,y,z),(1.,0.,0.),w,d,h,d/2)
    return (x,y,z,w,d,h)
def assert_box(m,e,params):
    x,y,z,w,d,h=params;v,vol=mesh(m,e)
    need(np.allclose(v.min(0),(x,y,z),atol=1e-6,rtol=0) and np.allclose(v.max(0),(x+w,y+d,z+h),atol=1e-6,rtol=0)
        and math.isclose(vol,w*d*h,abs_tol=1e-6,rel_tol=1e-7),"Native box differs from XML")
def compile_managed_external(source,raw,destination,*,source_sha):
    source=Path(source);destination=Path(destination)
    need(source.is_file() and not source.is_symlink() and source.resolve()!=destination.resolve(),"Invalid source")
    need(snapshot_source(source).source_sha256==source_sha,"Source SHA mismatch")
    p=project_ifc(source)
    before=bind_document(parse_xml(p.xml,expected_source_sha256=source_sha),projection=p)
    full=restore_projected_final_state(source,raw,source_sha=source_sha)
    after=bind_document(parse_xml(full,expected_source_sha256=source_sha),projection=p,verify_native_edges=False)
    d=graph_diff(before.graph,after.graph);old=before.graph.by_id();new=after.graph.by_id()
    m=ifcopenshell.open(str(source));initial=audit.findings(m);old_records=audit.records(m)
    changed=set();removed=set();created_products=set();deleted_products=set();checks=[];dependency_report={}
    edges=lambda rows:{(e.relation,e.source,e.target) for e in rows}
    added=edges(d.added_edges);deleted=edges(d.removed_edges)
    if len(d.changed_nodes)==1 and not d.removed_nodes and len(d.added_nodes) in (1,2) and old[d.changed_nodes[0]].kind=="Space":
        from src.runtime.external_space_topology import split
        prev=old[d.changed_nodes[0]];kept=new[prev.id]
        ns=[new[k] for k in d.added_nodes]
        far=next((n for n in ns if n.kind=="Space"),None);wall=next((n for n in ns if n.kind=="Wall"),None)
        need(kept.kind=="Space" and far is not None and (len(ns)==1 or wall is not None),"Unsupported partition state")
        changed,removed,created_products,checks,dependency_report=split(m,prev,kept,far,wall,old,new,source_sha)
        op="PARTITION_SPACE_PHYSICAL" if wall else "PARTITION_SPACE_LOGICAL"
    elif len(d.changed_nodes)==1 and len(d.removed_nodes)==1 and not d.added_nodes and old[d.changed_nodes[0]].kind=="Space":
        from src.runtime.external_space_topology import merge
        prev=old[d.changed_nodes[0]];kept=new[prev.id];drop=old[d.removed_nodes[0]]
        need(kept.kind==drop.kind=="Space","Unsupported merge state")
        changed,removed,created_products,checks,dependency_report=merge(m,prev,kept,drop,source_sha)
        deleted_products={drop.ifc_guid};op="MERGE_SPACES_LOGICAL"
    elif len(d.added_nodes)==2 and not d.removed_nodes and not d.changed_nodes and not deleted:
        ns=[new[k] for k in d.added_nodes];opening=next((n for n in ns if n.kind=="Opening"),None);door=next((n for n in ns if n.kind=="Door"),None)
        need(opening is not None and door is not None,"Only hosted Opening plus Door pair supported")
        oa,da=dict(opening.attributes),dict(door.attributes)
        host=old.get(oa["host"])
        need(host is not None and host.kind=="Wall" and da["opening"]==opening.id and
             added=={("host_void",host.id,opening.id),("opening_fill",opening.id,door.id)},"Wrong hosted declarative delta")
        ha=dict(host.attributes);wall=m.by_guid(host.ifc_guid);level=storey(m,host,old)
        start=np.asarray(nums(ha,("x1","y1","z1")));end=np.asarray(nums(ha,("x2","y2","z2")));u=end-start;length=float(np.linalg.norm(u));u/=length
        need(abs(u[2])<1e-8,"Nonhorizontal wall")
        v=np.array([-u[1],u[0],0.]);off,sill,w,h=nums(oa,("offset","sill","width","height"))
        dw,dh=nums(da,("width","height"));t=float(ha["thickness"])
        need(math.isclose(w,dw,abs_tol=1e-8) and math.isclose(h,dh,abs_tol=1e-8) and off>1e-5 and off+w<length-1e-5 and sill+h<float(ha["height"])-1e-5,"Door/opening must fit within host")
        verts,uncutvol=mesh(m,wall,True);rel=verts-start;lo=float((rel@v).min());hi=float((rel@v).max())
        need(math.isclose(hi-lo,t,abs_tol=1e-6) and math.isclose(uncutvol,length*t*float(ha["height"]),abs_tol=1e-5,rel_tol=1e-7),"Host is not an exact rectangular prism")
        _,oldvol=mesh(m,wall);origin=start+off*u+np.array([0.,0.,sill])+(lo+hi)/2*v
        void=m.create_entity("IfcOpeningElement",GlobalId=opening.ifc_guid,PredefinedType="OPENING")
        slab=m.create_entity("IfcDoor",GlobalId=door.ifc_guid,PredefinedType="DOOR",OverallWidth=w,OverallHeight=h)
        box(m,void,origin,u,w,t+0.02,h,0.)
        box(m,slab,origin,u,w,min(0.04,t),h,0.)
        m.create_entity("IfcRelVoidsElement",GlobalId=guid(source_sha,"void:"+opening.ifc_guid),RelatingBuildingElement=wall,RelatedOpeningElement=void)
        m.create_entity("IfcRelFillsElement",GlobalId=guid(source_sha,"fill:"+door.ifc_guid),RelatingOpeningElement=void,RelatedBuildingElement=slab)
        changed|=append_relation(m,level,slab,source_sha,False);created_products={opening.ifc_guid,door.ifc_guid}
        def check_door(f):
            v=f.by_guid(opening.ifc_guid);door_e=f.by_guid(door.ifc_guid);wall_e=f.by_guid(host.ifc_guid)
            need(len(v.VoidsElements)==1 and v.VoidsElements[0].RelatingBuildingElement==wall_e and len(door_e.FillsVoids)==1 and door_e.FillsVoids[0].RelatingOpeningElement==v,"Native door relationship mismatch")
            _,newvol=mesh(f,wall_e)
            need(math.isclose(oldvol-newvol,w*h*t,abs_tol=1e-5,rel_tol=1e-6),"Opening overlaps or does not cut full host")
            mesh(f,door_e)
        checks.append(check_door);op="CREATE_HOSTED_DOOR"
    elif len(d.added_nodes)==1 and not d.changed_nodes and not d.removed_nodes and not deleted:
        n=new[d.added_nodes[0]];a=dict(n.attributes)
        need(n.kind=="Space" and added=={("aggregated_in_storey",a["level"],n.id)},"Only independent cuboid space creation supported")
        level=storey(m,n,new);e=m.create_entity("IfcSpace",GlobalId=n.ifc_guid,CompositionType="ELEMENT")
        params=space_box(m,e,n);changed|=append_relation(m,level,e,source_sha,True);created_products={n.ifc_guid}
        checks.append(lambda f:assert_box(f,f.by_guid(n.ifc_guid),params));op="CREATE_SPACE"
    elif len(d.changed_nodes)==1 and not d.added_nodes and not d.removed_nodes and not added and not deleted:
        n=new[d.changed_nodes[0]];prev=old[n.id]
        need(n.kind==prev.kind=="Space" and n.ifc_guid==prev.ifc_guid and dict(n.attributes)["level"]==dict(prev.attributes)["level"],"Only independent cuboid resize/translation supported")
        from src.runtime.external_space_dependencies import update_space
        e=m.by_guid(n.ifc_guid)
        changed,removed,params,dependency_report=update_space(m,e,prev,n)
        checks.append(lambda f:assert_box(f,f.by_guid(n.ifc_guid),params));op="UPDATE_SPACE"
    elif len(d.removed_nodes)==1 and not d.added_nodes and not d.changed_nodes and not added:
        n=old[d.removed_nodes[0]]
        expected_edges=edges(e for e in before.graph.edges if e.source==n.id or e.target==n.id)
        need(n.kind=="Space" and deleted==expected_edges and
             all((rel=="aggregated_in_storey" and right==n.id) or
                 (rel=="space_boundary" and left==n.id) for rel,left,right in deleted),
             "Unsupported Space removal delta")
        from src.runtime.external_space_dependencies import plan_delete
        changed,removed,dependency_report=plan_delete(m,m.by_guid(n.ifc_guid));op="DELETE_SPACE";deleted_products={n.ifc_guid}
    else:raise ManagedEditBlocked("Unsupported managed state delta")
    expected=audit.records(m)
    need(set(old_records)-set(expected)==removed and {k for k in old_records.keys()&expected.keys() if old_records[k]!=expected[k]}==changed,"Unexpected original native record delta")
    need(not(audit.findings(m)-initial),"New or changed inherited native defect")
    source_products={e.GlobalId for e in ifcopenshell.open(str(source)).by_type("IfcProduct")}
    final_products={e.GlobalId for e in m.by_type("IfcProduct")}
    need(final_products-source_products==created_products and source_products-final_products==deleted_products,"Unexpected product inventory")
    expected_graph=canonical_graph(after.graph)
    def writer(path):g._write_exact_native(m,path,force_exact=True)
    def validator(path):
        f=ifcopenshell.open(str(path));need(f.schema_identifier==m.schema_identifier and audit.records(f)==expected,"Native roundtrip state drift")
        need(not(audit.findings(f)-initial),"Reopened IFC defect drift")
        for check in checks:check(f)
        projection=project_ifc(path);bound=bind_document(parse_xml(projection.xml,expected_source_sha256=projection.source.source_sha256),projection=projection)
        need(canonical_graph(bound.graph)==expected_graph,"Reprojected managed state differs")
        need(snapshot_source(source).source_sha256==source_sha,"Source drift before commit")
    stage_and_commit(destination,writer,validator)
    return {"status":"PASS","policy":POLICY,"operation":op,"changed_original_records":len(changed),"removed_original_records":len(removed),"new_records":len(set(expected)-set(old_records)),"source_findings":sum(initial.values()),"introduced_or_changed_findings":0,"reprojected_graph_equal":True,"original_source_sha256":source_sha,"dependencies":dependency_report}
