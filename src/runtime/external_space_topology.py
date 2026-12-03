"""Prospective bounded space topology edits from complete managed state.

Physical split: one real new wall and two boxes, exact original face clipping,
no implicit wall connections or fabricated metadata. Logical split/merge:
boundary-free boxes only. No target data or historical replay.
"""
import math
import numpy as np
import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.placement
from src.runtime.external_managed_state import need,nums,space_box,assert_box,append_relation,storey,guid,remove_ids
from src.runtime.external_space_dependencies import classify_relations,geometry_roots,layers_for,owned_closure,update_space,plan_delete
from src.runtime.space_partition_preflight import _exact_box,_surface_polygon
from src.runtime.space_partition_sandbox import _rectangular_face_geometry
from src.runtime.ifc_mutations import create_standalone_wall

TOL=1e-6
def close(a,b):return np.allclose(a,b,atol=TOL,rtol=0)
def box(node):
    p=nums(dict(node.attributes),("x","y","z","width","depth","height"))
    return np.array(p[:3]),np.array(p[:3])+np.array(p[3:])
def positive(b):return bool(np.all(b[1]-b[0]>TOL))
def volume(b):return float(np.prod(b[1]-b[0]))
def overlap(a,b):return float(np.prod(np.maximum(np.minimum(a[1],b[1])-np.maximum(a[0],b[0]),0.)))
def prove_union(whole,parts,gap=None):
    need(positive(whole) and all(positive(b) for b in parts),"Degenerate Space partition")
    allboxes=list(parts)+([gap] if gap is not None else [])
    for i,b in enumerate(allboxes):
        need(np.all(b[0]>=whole[0]-TOL) and np.all(b[1]<=whole[1]+TOL),"Partition outside source Space")
        for other in allboxes[:i]:need(overlap(b,other)<1e-8,"Overlapping Space partition")
    need(math.isclose(sum(volume(b) for b in allboxes),volume(whole),abs_tol=1e-6,rel_tol=1e-8),"Space volume not conserved")
    axes=[]
    for axis in (0,1):
        transverse=[i for i in range(3) if i!=axis]
        if all(close(b[0][transverse],whole[0][transverse]) and close(b[1][transverse],whole[1][transverse]) for b in allboxes):
            ordered=sorted(allboxes,key=lambda b:b[0][axis])
            if abs(ordered[0][0][axis]-whole[0][axis])<=TOL and abs(ordered[-1][1][axis]-whole[1][axis])<=TOL and all(abs(a[1][axis]-b[0][axis])<=TOL for a,b in zip(ordered,ordered[1:])):
                if gap is None or ordered[1] is gap:axes.append(axis)
    need(len(axes)==1,"Require unique full-width horizontal partition")
    return axes[0]

def guard_other_spaces(m,excluded,whole):
    for s in m.by_type("IfcSpace"):
        if s.GlobalId in excluded:continue
        b=_exact_box(s,kind="IfcSpace")
        need(overlap(b,whole)<1e-8,"Partition overlaps another native Space")

def guard_wall_interference(m,wall,gap):
    # Conservative bounding-box collision check; unknown represented geometry
    # is a blocker. Do not change existing adjacent product placement.
    opts=ifcopenshell.geom.settings();opts.set(opts.USE_WORLD_COORDS,True)
    for e in m.by_type("IfcElement"):
        if e==wall or not e.Representation:continue
        try:
            shape=ifcopenshell.geom.create_shape(opts,e)
            v=np.asarray(shape.geometry.verts,dtype=float).reshape((-1,3))
        except Exception as ex:raise ValueError("Unverifiable adjacent product geometry") from ex
        need(len(v)>0 and np.isfinite(v).all(),"Unverifiable adjacent product geometry")
        need(overlap((v.min(0),v.max(0)),gap)<1e-8,"New wall intersects existing product bounding box")

def area(b,axis):return float(np.prod([(b[1]-b[0])[i] for i in range(3) if i!=axis]))
def clip(face,b,axis):
    a=np.maximum(face[0],b[0]);z=np.minimum(face[1],b[1])
    if np.any(z<a-TOL) or any(z[i]-a[i]<=TOL for i in range(3) if i!=axis):return None
    a[axis]=z[axis]=face[0][axis]
    return a,z
def source_faces(m,room,whole):
    faces=[];covered=set()
    for r in room.BoundedBy:
        need(r.is_a()=="IfcRelSpaceBoundary" and r.Name=="1stLevel" and
            r.PhysicalOrVirtualBoundary=="PHYSICAL" and r.RelatedBuildingElement is not None and
            r.RelatedBuildingElement.is_a() in ("IfcWall","IfcSlab","IfcDoor","IfcWindow") and
            not m.get_inverse(r),"Unsupported original boundary class or dependencies")
        geom=r.ConnectionGeometry
        need(geom is not None and geom.is_a()=="IfcConnectionSurfaceGeometry" and geom.SurfaceOnRelatedElement is None and geom.SurfaceOnRelatingElement is not None,"Unsupported two-sided or missing boundary geometry")
        surf=geom.SurfaceOnRelatingElement
        if surf.is_a("IfcCurveBoundedPlane"):need(not surf.InnerBoundaries,"Boundary holes unsupported")
        lo,hi,axis,normal=_surface_polygon(room,r)
        need(np.all(lo>=whole[0]-TOL) and np.all(hi<=whole[1]+TOL),"Boundary exceeds original room")
        side=0 if abs(lo[axis]-whole[0][axis])<=TOL else 1 if abs(lo[axis]-whole[1][axis])<=TOL else None
        need(side is not None and abs(normal[axis]-(2*side-1))<=TOL,"Boundary is not outward on original face")
        if r.RelatedBuildingElement.is_a() in ("IfcWall","IfcSlab"):
            expect=whole[1].copy();start=whole[0].copy();start[axis]=expect[axis]=lo[axis]
            need(close(start,lo) and close(expect,hi),"Source primary boundary is not full-face rectangle")
            need((axis,side) not in covered,"Duplicate primary boundary face")
            covered.add((axis,side))
        faces.append((r,(lo,hi),axis,normal))
    need(covered in ({(a,s) for a in (0,1) for s in (0,1)}, {(a,s) for a in range(3) for s in (0,1)}),
         "Require four complete wall faces and either both or neither horizontal faces")
    for r,b,axis,normal in faces:
        if r.RelatedBuildingElement.is_a() in ("IfcDoor","IfcWindow"):
            need((axis,0 if normal[axis]<0 else 1) in covered,"Opening boundary not on covered face")
    return faces,covered

def split_metadata(room,types,defs):
    # Existing room identity and narrow non-geometric instance semantics retained.
    # New room receives no inferred metadata or type; QTO split needs explicit policy.
    for r in types:
        need(not r.RelatingType.HasPropertySets and not r.RelatingType.RepresentationMaps,"Space type geometry metadata unsupported")
    for r in defs:
        d=r.RelatingPropertyDefinition
        need(d.is_a("IfcPropertySet") and d.Name in ("Pset_SpaceCommon","Pset_SpaceHeaterTypeCommon")
             and all(p.is_a("IfcPropertySingleValue") and p.Name in ("Reference","IsExternal") for p in d.HasProperties),
             "Partition/merge quantity or metadata semantics unsupported")

def replace_body(m,room,node):
    roots,reps=geometry_roots(m,room);layers=layers_for(m,reps)
    ids=owned_closure(m,roots,{room.id()}|{r.id() for r in layers})
    need({e.id() for e in roots+list(reps)}<=ids,"Shared source geometry")
    params=space_box(m,room,node)
    rep=room.Representation.Representations[0]
    for r in layers:r.AssignedItems=tuple(rep if e==reps[0] else e for e in r.AssignedItems)
    remove_ids(m,ids)
    return {room.id()}|{r.id() for r in layers},ids,params

def geometry(m,room,b,normal):
    # New Space placements created by space_box are translation-only.
    matrix=ifcopenshell.util.placement.get_local_placement(room.ObjectPlacement)
    need(close(matrix[:3,:3],np.eye(3)),"New Space frame not axis aligned")
    return _rectangular_face_geometry(m,b[0]-matrix[:3,3],b[1]-matrix[:3,3],normal)

def split(m,prev,kept,newroom,newwall,old,new,sha):
    room=m.by_guid(prev.ifc_guid)
    agg,types,defs,bounds=classify_relations(m,room);split_metadata(room,types,defs)
    whole=box(prev);need(all(close(a,b) for a,b in zip(_exact_box(room,kind="IfcSpace"),whole)),"Original geometry differs")
    parts=[box(kept),box(newroom)]
    need(all(dict(n.attributes)["level"]==dict(prev.attributes)["level"] for n in (kept,newroom)),"Split crosses storeys")
    guard_other_spaces(m,{room.GlobalId},whole)
    wall=None;gap=None;faces=[];covered=set();changed=set();removed=set();created={newroom.ifc_guid}
    if newwall is not None:
        need(bool(bounds),"Physical split requires verified existing boundary inventory")
        faces,covered=source_faces(m,room,whole)
        a=dict(newwall.attributes);level=storey(m,newwall,new)
        need(level==agg.RelatingObject,"Partition wall crosses storeys")
        # Existing trusted writer, no LLM-callable operation or task constants.
        from src.runtime.external_source_delta import records
        before=records(m)
        create_standalone_wall(m,a,newwall.ifc_guid,level.GlobalId)
        wall=m.by_guid(newwall.ifc_guid);gap=_exact_box(wall,kind="IfcWall")
        after=records(m)
        need(set(before)<=set(after),"Wall creation deleted original records")
        changed={i for i in before if before[i]!=after[i]}
        memberships=[r for r in m.get_inverse(wall) if r.is_a("IfcRelContainedInSpatialStructure")]
        need(len(memberships)==1 and memberships[0].RelatingStructure==level and changed<= {memberships[0].id()},"Wall creation changed unrelated records")
        guard_wall_interference(m,wall,gap);created.add(wall.GlobalId)
    else:need(not bounds,"Logical partition cannot discard native boundary geometry")
    cut=prove_union(whole,parts,gap)
    # Plan every source face before mutating room geometry. Do not clip openings.
    patches=[];oldgeom=[]
    for r,face,axis,normal in faces:
        clipped=[clip(face,b,axis) for b in parts]
        valid=[i for i,b in enumerate(clipped) if b is not None]
        occluded=clip(face,gap,axis)
        total=sum(area(clipped[i],axis) for i in valid)+(area(occluded,axis) if occluded is not None else 0.)
        need(valid and math.isclose(total,area(face,axis),abs_tol=1e-6,rel_tol=1e-8),"Boundary area not conserved")
        if r.RelatedBuildingElement.is_a() in ("IfcDoor","IfcWindow"):
            need(len(valid)==1 and occluded is None and math.isclose(area(clipped[valid[0]],axis),area(face,axis),abs_tol=1e-6),"Partition intersects opening boundary")
        oldgeom.append(r.ConnectionGeometry);patches.append((r,clipped,valid,normal))
    boundary_ids={r.id() for r,_,_,_ in patches}
    closure=owned_closure(m,oldgeom,boundary_ids)
    need({e.id() for e in oldgeom}<=closure,"Shared original boundary geometry")
    c,d,p=replace_body(m,room,kept);changed|=c;removed|=d
    far=m.create_entity("IfcSpace",GlobalId=newroom.ifc_guid,CompositionType="ELEMENT")
    params2=space_box(m,far,newroom);changed|=append_relation(m,agg.RelatingObject,far,sha,True)
    rooms=[room,far];expect=[]
    for r,clipped,valid,normal in patches:
        for j,i in enumerate(valid):
            dest=rooms[i];b=clipped[i];geom=geometry(m,dest,b,normal)
            if j==0:
                r.RelatingSpace=dest;r.ConnectionGeometry=geom;changed.add(r.id());link=r
            else:
                link=m.create_entity("IfcRelSpaceBoundary",GlobalId=guid(sha,"split:"+r.GlobalId+":"+dest.GlobalId),
                    Name=r.Name,Description=r.Description,RelatingSpace=dest,RelatedBuildingElement=r.RelatedBuildingElement,
                    ConnectionGeometry=geom,PhysicalOrVirtualBoundary=r.PhysicalOrVirtualBoundary,
                    InternalOrExternalBoundary=r.InternalOrExternalBoundary)
            expect.append((link.GlobalId,dest.GlobalId,link.RelatedBuildingElement.GlobalId,b,normal))
    remove_ids(m,closure);removed|=closure
    if wall:
        for dest,b in zip(rooms,parts):
            near=b[1][cut]<=gap[0][cut]+TOL
            lo=b[0].copy();hi=b[1].copy();lo[cut]=hi[cut]=b[1][cut] if near else b[0][cut]
            normal=np.zeros(3);normal[cut]=1 if near else -1
            link=m.create_entity("IfcRelSpaceBoundary",GlobalId=guid(sha,"divider:"+dest.GlobalId+":"+wall.GlobalId),
                Name="1stLevel",RelatingSpace=dest,RelatedBuildingElement=wall,
                ConnectionGeometry=geometry(m,dest,(lo,hi),normal),PhysicalOrVirtualBoundary="PHYSICAL",InternalOrExternalBoundary="INTERNAL")
            expect.append((link.GlobalId,dest.GlobalId,wall.GlobalId,(lo,hi),normal))
    roomguid=room.GlobalId;farguid=far.GlobalId
    def check(f):
        assert_box(f,f.by_guid(roomguid),p);assert_box(f,f.by_guid(farguid),params2)
        actual={r.GlobalId for u in (roomguid,farguid) for r in f.by_guid(u).BoundedBy}
        need(actual=={r[0] for r in expect},"Unexpected native boundary inventory")
        for rg,sg,eg,b,norm in expect:
            r=f.by_guid(rg)
            need(r.RelatingSpace.GlobalId==sg and r.RelatedBuildingElement.GlobalId==eg,"Boundary endpoints differ")
            lo,hi,ax,normal=_surface_polygon(f.by_guid(sg),r)
            need(close(lo,b[0]) and close(hi,b[1]) and close(normal,norm),"Boundary face geometry differs")
    return changed,removed,created,[check],{"cut_axis":"xy"[cut],"source_boundary_count":len(faces),
        "result_boundary_count":len(expect),"source_full_shell":len(covered)==6,"volume_conserved":True,
        "new_room_metadata_inferred":False}

def merge(m,prev,kept,drop,sha):
    a=m.by_guid(prev.ifc_guid);b=m.by_guid(drop.ifc_guid)
    aa,at,ad,ab=classify_relations(m,a);ba,bt,bd,bb=classify_relations(m,b)
    need(aa.RelatingObject==ba.RelatingObject and not ab and not bb and not bt and not bd,"Only boundary-free metadata-free removed Space merge supported")
    need(dict(prev.attributes)["level"]==dict(kept.attributes)["level"]==dict(drop.attributes)["level"],"Merge crosses storeys")
    split_metadata(a,at,ad)
    whole=box(kept);parts=[box(prev),box(drop)]
    for e,p in zip((a,b),parts):need(all(close(x,y) for x,y in zip(_exact_box(e,kind="IfcSpace"),p)),"Original merge geometry differs")
    axis=prove_union(whole,parts);guard_other_spaces(m,{a.GlobalId,b.GlobalId},whole)
    changed,removed,_=plan_delete(m,b)
    c,d,params=replace_body(m,a,kept);changed|=c;removed|=d;changed-=removed
    aguid=a.GlobalId
    return changed,removed,set(),[lambda f:assert_box(f,f.by_guid(aguid),params)],{"merge_axis":"xy"[axis],"volume_conserved":True,"removed_room_metadata_inferred":False}
