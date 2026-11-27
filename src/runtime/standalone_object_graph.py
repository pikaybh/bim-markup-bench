"""Offline whole-graph v3 object-level geometry abstraction.

All residual native records remain explicit; no original IFC supplies data.
Only exclusively owned simple extrusion depths and local placement origins
are lifted into object fields. These are native-unit/local-frame parameters,
not inferred world dimensions. Other geometry remains native state.
"""
from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
import math
from pathlib import Path

from lxml import etree

from src.runtime import standalone_ifc_graph as g

Q=g.Q
OBJECTS={
    "IfcWall":"Wall","IfcSlab":"Slab","IfcColumn":"Column",
    "IfcOpeningElement":"Opening","IfcWindow":"Window","IfcDoor":"Door",
    "IfcSpace":"Space",
}
NATIVE={v:k for k,v in OBJECTS.items()}
FIELDS=("extrusionDepth","localOrigin")


def _serialize(root):
    return etree.tostring(root,encoding="utf-8",xml_declaration=True)


def _refs(value,quota,depth=0):
    quota[0]+=1
    g.need(quota[0]<=g.MAX_NODES and depth<=g.MAX_DEPTH-4,
           "Object value exceeds reference scan quota")
    if type(value) is str and value.startswith("#"):
        yield g._id(value[1:])
    elif type(value) is list:
        for item in value:
            yield from _refs(item,quota,depth+1)
    elif type(value) is dict:
        for item in value.values():
            yield from _refs(item,quota,depth+1)


def _index(root):
    rows={}
    incoming=defaultdict(list)
    quota=[0]
    for n in root:
        idx=g._id(n.get("id"))
        g.need(idx not in rows,"Duplicate object/resource ID")
        rows[idx]=n
        for key,raw in n.attrib.items():
            if key=="id":
                continue
            for ref in _refs(g._read_compact_value(raw),quota):
                incoming[ref].append((idx,key))
    return rows,incoming


def _bindings(root):
    """Compute exact structural ownership from declared graph, not source."""
    rows,incoming=_index(root)
    def attr_ref(row,key,cls):
        if row is None or key not in row.attrib:
            return None
        value=g._read_compact_value(row.get(key))
        if type(value) is not str or not value.startswith("#"):
            return None
        child=rows.get(g._id(value[1:]))
        return child if child is not None and child.tag==Q+cls else None
    def owned(child,parent,key):
        return (child is not None and
                incoming[g._id(child.get("id"))]==[(g._id(parent.get("id")),key)])
    def array_refs(row,key):
        if row is None or key not in row.attrib:
            return []
        values=g._read_compact_value(row.get(key))
        if type(values) is not list:
            return []
        if not all(type(v) is str and v.startswith("#") for v in values):
            return []
        return [rows.get(g._id(v[1:])) for v in values]
    result={}
    for idx,obj in rows.items():
        if obj.tag[len(Q):] not in OBJECTS:
            continue
        fields={}
        rep=attr_ref(obj,"Representation","IfcProductDefinitionShape")
        if owned(rep,obj,"Representation"):
            bodies=[r for r in array_refs(rep,"Representations")
                    if r is not None and r.get("RepresentationIdentifier")=="s:Body"]
            if len(bodies)==1:
                body=bodies[0]
                items=array_refs(body,"Items")
                if (body.tag==Q+"IfcShapeRepresentation"
                    and body.get("RepresentationType")=="s:SweptSolid"
                    and owned(body,rep,"Representations")
                    and len(items)==1 and items[0] is not None
                    and items[0].tag==Q+"IfcExtrudedAreaSolid"
                    and owned(items[0],body,"Items")):
                    solid=items[0]
                    direction=attr_ref(solid,"ExtrudedDirection","IfcDirection")
                    # Only vertical extrusion in the solid's own local frame.
                    if direction is not None and g._read_compact_value(
                        direction.get("DirectionRatios","[]"))==[0.,0.,1.]:
                        fields["extrusionDepth"]=(g._id(solid.get("id")),"Depth")
        placement=attr_ref(obj,"ObjectPlacement","IfcLocalPlacement")
        if placement is not None:
            pid=g._id(placement.get("id"))
            # Other local placements may inherit this frame. Their positions
            # deliberately follow the parent; other products cannot share it.
            owners=[(i,k) for i,k in incoming[pid]
                    if not (k=="PlacementRelTo" and rows[i].tag==Q+"IfcLocalPlacement")]
            if owners==[(idx,"ObjectPlacement")]:
                axis=attr_ref(placement,"RelativePlacement","IfcAxis2Placement3D")
                if owned(axis,placement,"RelativePlacement"):
                    point=attr_ref(axis,"Location","IfcCartesianPoint")
                    if owned(point,axis,"Location"):
                        fields["localOrigin"]=(g._id(point.get("id")),"Coordinates")
        result[idx]=fields
    return rows,result


def _field_value(field,raw):
    v=g._read_compact_value(raw)
    if field=="extrusionDepth":
        g.need(type(v) is float and math.isfinite(v) and 0<v<1e8,
               "Expected positive finite native extrusion depth")
    else:
        g.need(type(v) is list and len(v)==3 and
               all(type(x) is float and math.isfinite(x) and abs(x)<1e8 for x in v),
               "Expected three finite native local coordinates")
    return g._compact_lexical(v)


def lift_object_graph(compact:bytes)->bytes:
    """Exact inverse required: no duplicated or discarded native values."""
    g.expand_compact_graph_xml(compact)
    original=g._parse(compact)
    rows,bindings=_bindings(original)
    high=etree.Element(Q+"IfcGraph",nsmap={None:g.NS},
                       attrib={"version":"3","schema":original.get("schema")})
    objects=g._node(high,"Objects")
    resources=g._node(high,"Resources")
    for idx,row in rows.items():
        node=deepcopy(row)
        if idx in bindings:
            node.tag=Q+OBJECTS[row.tag[len(Q):]]
            for field,(rid,key) in bindings[idx].items():
                g.need(key in rows[rid].attrib,"Missing native lifted value")
                node.set(field,_field_value(field,rows[rid].get(key)))
            objects.append(node)
        else:
            resources.append(node)
    residual={g._id(n.get("id")):n for n in resources}
    for fields in bindings.values():
        for rid,key in fields.values():
            g.need(rid in residual and key in residual[rid].attrib,
                   "Conflicting lifted resource")
            del residual[rid].attrib[key]
    raw=_serialize(high)
    g.need(expand_object_graph(raw)==compact,"Object abstraction lost native state")
    return raw


def expand_object_graph(raw:bytes)->bytes:
    """Restore exact compact v2 using declared object values and residuals."""
    high=g._parse(raw)
    g._shape(high,"IfcGraph",("version","schema"))
    g.need(high.get("version")=="3" and high.get("schema") in g.SCHEMAS,
           "Unsupported object graph version/schema")
    g.need([c.tag for c in high]==[Q+"Objects",Q+"Resources"],
           "Object and resource sections required")
    root=etree.Element(Q+"IfcGraph",nsmap={None:g.NS},
                       attrib={"version":"2","schema":high.get("schema")})
    supplied={}
    for section in high:
        g.need(not section.attrib and not (section.text or "").strip(),
               "Unexpected object graph section")
        for child in section:
            g.need(len(child)==0 and not (child.text or "").strip(),
                   "Only declarative object/resource records")
            node=deepcopy(child)
            idx=g._id(node.get("id"))
            if section.tag==Q+"Objects":
                cls=NATIVE.get(node.tag[len(Q):])
                g.need(cls is not None,"Unsupported object class")
                node.tag=Q+cls
                g.need(idx not in supplied,"Duplicate object ID")
                supplied[idx]={key:node.attrib.pop(key) for key in FIELDS
                               if key in node.attrib}
            else:
                g.need(node.tag[len(Q):] not in OBJECTS,
                       "BIM object cannot be hidden in resources")
                g.need(not set(node.attrib).intersection(FIELDS),
                       "Lifted field outside object")
            root.append(node)
    g.need(0<len(root)<=g.MAX_ENTITIES,"Object graph entity quota")
    root[:]=sorted(root,key=lambda e:g._id(e.get("id")))
    rows,bindings=_bindings(root)
    g.need(set(supplied)==set(bindings),"Incomplete object inventory")
    for idx,fields in bindings.items():
        g.need(set(supplied[idx])==set(fields),
               "Missing or ineligible object-level geometry field")
        for field,(rid,key) in fields.items():
            g.need(key not in rows[rid].attrib,"Duplicate native/lifted value")
            rows[rid].set(key,_field_value(field,supplied[idx][field]))
    # Canonical native attribute ordering is needed for exact v2 inversion.
    schema=g.ifcopenshell.ifcopenshell_wrapper.schema_by_name(root.get("schema"))
    for n in root:
        try:
            decl=schema.declaration_by_name(n.tag[len(Q):]).as_entity()
            g.need(decl is not None,"Invalid IFC entity class")
            attrs=dict(n.attrib)
            n.attrib.clear()
            n.set("id",attrs.pop("id"))
            for field in decl.all_attributes():
                if field.name() in attrs:
                    n.set(field.name(),attrs.pop(field.name()))
            g.need(not attrs,"Unknown IFC attribute in object graph")
        except g.StandaloneGraphError:
            raise
        except Exception as exc:
            raise g.StandaloneGraphError("Invalid object/resource schema") from exc
    compact=_serialize(root)
    g.expand_compact_graph_xml(compact)
    return compact


def export_object_source(source:Path)->bytes:
    return lift_object_graph(g.export_compact_source(source))


def compile_object_graph(raw:bytes,destination:Path):
    return g.compile_compact_graph(expand_object_graph(raw),destination)


def compile_object_graph_source_delta(raw:bytes,destination:Path,*,
                                      trusted_source:Path,source_sha256:str):
    return g.compile_compact_graph_source_delta(
        expand_object_graph(raw),destination,trusted_source=trusted_source,
        source_sha256=source_sha256)
