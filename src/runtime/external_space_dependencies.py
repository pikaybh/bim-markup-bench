"""Prospective space dependency policy. No task targets or generated programs.

Only room-owned first-level boundaries and explicit membership detachments are
removed. Geometry updates do not alter boundary-bearing rooms. Unknown or
shared geometry-dependent metadata fails closed.
"""
import math
from src.runtime.external_managed_state import need,nums,space_box,remove_ids
import ifcopenshell.util.unit

def refs(v):
    import ifcopenshell
    if isinstance(v,ifcopenshell.entity_instance) and v.id()>0:yield v
    elif isinstance(v,tuple):
        for x in v:yield from refs(x)

def allowed_resource(e):
    return any(e.is_a(c) for c in ("IfcRepresentationItem","IfcRepresentation",
        "IfcProductRepresentation","IfcObjectPlacement","IfcProfileDef",
        "IfcConnectionGeometry","IfcProperty","IfcPhysicalQuantity",
        "IfcPropertySetDefinition")) and not e.is_a("IfcGeometricRepresentationContext")

def owned_closure(m,roots,detached):
    candidates=set();stack=list(roots)
    while stack:
        e=stack.pop()
        if e.id() in candidates or not allowed_resource(e):continue
        candidates.add(e.id())
        for attr in e:stack.extend(refs(attr))
    while True:
        shared={i for i in candidates if any(p.id() not in candidates|detached for p in m.get_inverse(m.by_id(i)))}
        if not shared:break
        candidates-=shared
    return candidates

def geometry_roots(m,room):
    need(room.Representation is not None and room.ObjectPlacement is not None,"Missing Space geometry")
    need(not any(x.is_a("IfcObjectPlacement") for x in m.get_inverse(room.ObjectPlacement)),"Space has dependent placement")
    reps=tuple(room.Representation.Representations)
    need(len(reps)==1 and reps[0].RepresentationIdentifier=="Body" and reps[0].RepresentationType=="SweptSolid",
         "Only single swept solid Space geometry supported")
    need(len(reps[0].Items)==1 and reps[0].Items[0].is_a()=="IfcExtrudedAreaSolid"
         and set(m.get_inverse(reps[0].Items[0]))=={reps[0]},
         "Unsupported shared or styled Space body item")
    return [room.Representation,room.ObjectPlacement],reps

def layers_for(m,reps):
    byid={}
    for rep in reps:
        for inv in m.get_inverse(rep):
            if inv.is_a("IfcPresentationLayerAssignment"):
                need(inv.is_a()=="IfcPresentationLayerAssignment","Unsupported styled presentation layer")
                byid[inv.id()]=inv
    return list(byid.values())

def classify_relations(m,room):
    memberships=[];types=[];defs=[];boundaries=[]
    for r in m.get_inverse(room):
        if r.is_a()=="IfcRelAggregates" and room in r.RelatedObjects and r.RelatingObject.is_a("IfcBuildingStorey"):
            memberships.append(r)
        elif r.is_a()=="IfcRelDefinesByType" and room in r.RelatedObjects and r.RelatingType.is_a("IfcSpaceType"):
            types.append(r)
        elif r.is_a()=="IfcRelDefinesByProperties" and room in r.RelatedObjects and r.RelatingPropertyDefinition.is_a() in ("IfcPropertySet","IfcElementQuantity"):
            defs.append(r)
        elif r.is_a()=="IfcRelSpaceBoundary" and r.RelatingSpace==room and r.RelatedBuildingElement is not None:
            boundaries.append(r)
        else:need(False,"Space has unsupported native dependency: "+r.is_a())
    need(len(memberships)==1 and len(types)<=1,"Ambiguous Space membership or type")
    return memberships[0],types,defs,boundaries

def plan_delete(m,room):
    agg,types,defs,bounds=classify_relations(m,room)
    roots,reps=geometry_roots(m,room);layers=layers_for(m,reps)
    removed={room.id()};updates=[];root_ids={x.id() for x in roots}|{x.id() for x in reps}
    for rel in [agg,*types,*defs]:
        need(not m.get_inverse(rel),"Externally referenced Space relationship")
        remaining=tuple(x for x in rel.RelatedObjects if x!=room)
        if remaining:updates.append((rel,"RelatedObjects",remaining))
        else:
            removed.add(rel.id())
            if rel in defs:
                definition=rel.RelatingPropertyDefinition
                if set(m.get_inverse(definition))=={rel}:roots.append(definition);root_ids.add(definition.id())
    for b in bounds:
        need(not m.get_inverse(b),"Space boundary has external inverse dependency")
        removed.add(b.id())
        if b.ConnectionGeometry:
            need(b.ConnectionGeometry.is_a("IfcConnectionSurfaceGeometry"),"Unsupported boundary connection geometry")
            roots.append(b.ConnectionGeometry)
            # Shared boundary geometry may remain; never remove other boundary records.
    for layer in layers:
        remaining=tuple(x for x in layer.AssignedItems if x not in reps)
        if remaining:updates.append((layer,"AssignedItems",remaining))
        else:
            need(not m.get_inverse(layer),"Externally referenced empty layer")
            removed.add(layer.id())
    detached=removed|{e.id() for e,_,_ in updates}
    closure=owned_closure(m,roots,detached)
    need(root_ids<=closure,"Shared Space representation, placement or owned definition")
    # No retained record may reference a removed entity unless explicitly
    # detached. Membership edits are checked by the outer full-record oracle.
    removed|=closure
    for i in removed:
        need(all(x.id() in detached|removed for x in m.get_inverse(m.by_id(i))),"Unplanned inverse reference")
    for e,k,v in updates:setattr(e,k,v)
    remove_ids(m,removed)
    return {e.id() for e,_,_ in updates},removed,{"removed_boundaries":len(bounds),
        "type_links_detached":len(types),"property_links_detached":len(defs),"layer_links_detached":len(layers)}

def update_space(m,room,prev,node):
    agg,types,defs,bounds=classify_relations(m,room)
    need(not bounds,"Boundary-bearing Space resize requires explicit boundary geometry reconciliation")
    for r in types:
        t=r.RelatingType
        need(not t.HasPropertySets and not t.RepresentationMaps,"Geometry-dependent Space type metadata unsupported")
    roots,reps=geometry_roots(m,room);layers=layers_for(m,reps)
    closure=owned_closure(m,roots,{room.id()}|{l.id() for l in layers})
    need({x.id() for x in roots+list(reps)}<=closure,"Shared Space geometry")
    old=nums(dict(prev.attributes),("x","y","z","width","depth","height"))
    new=nums(dict(node.attributes),("x","y","z","width","depth","height"))
    qupdates=[]
    permitted={"GrossFloorArea":("IfcQuantityArea","AreaValue","AREAUNIT",old[3]*old[4],new[3]*new[4]),
        "GrossVolume":("IfcQuantityVolume","VolumeValue","VOLUMEUNIT",old[3]*old[4]*old[5],new[3]*new[4]*new[5]),
        "Height":("IfcQuantityLength","LengthValue","LENGTHUNIT",old[5],new[5])}
    for r in defs:
        d=r.RelatingPropertyDefinition
        if d.is_a("IfcPropertySet"):
            need(d.Name in ("Pset_SpaceCommon","Pset_SpaceHeaterTypeCommon") and all(
                 p.is_a("IfcPropertySingleValue") and p.Name in ("Reference","IsExternal") for p in d.HasProperties),
                 "Unknown or geometry-dependent Space property")
        else:
            need(d.Name=="Qto_SpaceBaseQuantities" and tuple(r.RelatedObjects)==(room,)
                 and set(m.get_inverse(d))=={r},"Shared or unknown Space quantity set")
            need(len({q.Name for q in d.Quantities})==len(d.Quantities),"Duplicate quantity names")
            for q in d.Quantities:
                need(q.Name in permitted,"Unsupported quantity meaning")
                cls,attr,unit,expected,value=permitted[q.Name]
                need(q.is_a()==cls and q.Unit is None and not q.Formula and set(m.get_inverse(q))=={d},
                     "Shared, explicit-unit or formula quantity unsupported")
                need(ifcopenshell.util.unit.get_project_unit(m,unit) is not None and
                     math.isclose(ifcopenshell.util.unit.calculate_unit_scale(m,unit),1.,abs_tol=1e-9),
                     "Quantity project unit not SI")
                need(math.isclose(float(getattr(q,attr)),expected,abs_tol=1e-6,rel_tol=1e-8),
                     "Source quantity inconsistent with projected geometry")
                if expected!=value:qupdates.append((q,attr,value))
    params=space_box(m,room,node)
    newrep=room.Representation.Representations[0]
    for layer in layers:
        layer.AssignedItems=tuple(newrep if x==reps[0] else x for x in layer.AssignedItems)
    for q,attr,value in qupdates:setattr(q,attr,value)
    remove_ids(m,closure)
    return {room.id()}|{l.id() for l in layers}|{q.id() for q,_,_ in qupdates},closure,params,{
        "quantity_updates":len(qupdates),"type_links_preserved":len(types),"property_links_preserved":len(defs),"layer_links_preserved":len(layers)}
