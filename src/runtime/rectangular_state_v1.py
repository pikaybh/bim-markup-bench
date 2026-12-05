"""Prospective rectangular-solid managed IFC state compiler.

Source-bound, not a normative BIXML schema. Complete final-state roster of
independent rectangular extrusions (Wall, Slab, Column). The native source
supplies immutable context and all opaque resources. Geometry, placement and
containment changes are derived from declarative state, not operation tags.
No external data, task IDs, grader, model API or frozen V2 changes.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import math
import re
import uuid

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.placement
import ifcopenshell.util.shape
import ifcopenshell.util.unit
import ifcopenshell.validate
from lxml import etree
import numpy as np

from src.runtime.transaction import stage_and_commit

NS = "urn:bim-markup-bench:prospective:rectangular-solids:v1"
Q = "{" + NS + "}"
SCHEMAS = {"IFC4", "IFC4X3", "IFC4X3_ADD2"}
KINDS = {"IfcWall", "IfcSlab", "IfcColumn"}
MAX_BYTES = 2_000_000
MAX_XML = 262144
MAX_ENTITIES = 10000
MAX_ROWS = 512
TOL = 1e-6
EPS = 1e-9
GUID = re.compile(r"[0-3][0-9A-Za-z_$]{21}")
FLOAT_FIELDS = ("x", "y", "z", "yaw", "length", "width", "height")


class RectangularStateError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise RectangularStateError(message)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def encode(root):
    return etree.tostring(root, encoding="utf-8", xml_declaration=True)


def _records(model):
    return {e.id(): (e.is_a(), str(e)) for e in model}


def _validate(model):
    need(model.schema_identifier in SCHEMAS, "Unsupported IFC schema")
    need(0 < len(list(model)) <= MAX_ENTITIES, "Native entity quota exceeded")
    gids = [x.GlobalId for x in model.by_type("IfcRoot")]
    need(all(isinstance(g, str) and GUID.fullmatch(g) for g in gids)
         and len(gids) == len(set(gids)), "Invalid or duplicate root GUID")
    logger = ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model, logger, express_rules=False)
    need(not logger.statements, "Native IFC schema validation failed")


def _upright(matrix):
    r = np.asarray(matrix, dtype=float)
    need(r.shape == (4, 4) and np.isfinite(r).all(), "Invalid placement matrix")
    a = r[:3, :3]
    need(np.allclose(a.T @ a, np.eye(3), atol=EPS, rtol=0)
         and abs(np.linalg.det(a)-1.) <= EPS
         and np.allclose(a[:, 2], (0., 0., 1.), atol=EPS, rtol=0),
         "Only proper upright rigid placement supported")
    return r


def _matrix(placement):
    if placement is None:
        return np.eye(4)
    seen = set()
    p = placement
    while p is not None:
        need(p.is_a("IfcLocalPlacement") and p.id() not in seen and len(seen) < 64
             and p.RelativePlacement is not None and p.RelativePlacement.is_a("IfcAxis2Placement3D"),
             "Unsupported or cyclic placement chain")
        seen.add(p.id())
        p = p.PlacementRelTo
    return _upright(ifcopenshell.util.placement.get_local_placement(placement))


def _rotation(yaw):
    t = math.radians(yaw)
    c, s = math.cos(t), math.sin(t)
    return np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])


def _yaw(value):
    return (value + 180.) % 360. - 180.


@dataclass(frozen=True)
class Solid:
    guid: str
    kind: str
    storey: str
    name: str | None
    x: float
    y: float
    z: float
    yaw: float
    length: float
    width: float
    height: float

    def __post_init__(self):
        need(isinstance(self.guid, str) and GUID.fullmatch(self.guid), "Invalid product GUID")
        need(self.kind in KINDS, "Unsupported product class")
        need(isinstance(self.storey, str) and GUID.fullmatch(self.storey), "Invalid storey GUID")
        need(self.name is None or (isinstance(self.name, str) and len(self.name) <= 255),
             "Invalid IFC label")
        need(all(math.isfinite(getattr(self, k)) for k in FLOAT_FIELDS), "Nonfinite geometry")
        need(max(abs(self.x), abs(self.y), abs(self.z)) <= 100000., "World position outside quota")
        need(all(1e-5 < getattr(self, k) <= 10000. for k in ("length", "width", "height")),
             "Invalid solid dimension")

    def attrs(self):
        result = {"ifcGuid": self.guid, "kind": self.kind, "storeyGuid": self.storey}
        if self.name is not None:
            result["name"] = self.name
        result.update({k: repr(float(getattr(self, k))) for k in FLOAT_FIELDS})
        return result


def _same_geometry(a, b):
    return (all(abs(getattr(a, k)-getattr(b, k)) <= EPS for k in FLOAT_FIELDS if k != "yaw")
            and abs(_yaw(a.yaw-b.yaw)) <= EPS)


def _check_mesh(entity, state):
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    shape = ifcopenshell.geom.create_shape(settings, entity)
    pts = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
    need(len(pts) >= 8 and np.isfinite(pts).all(), "Native mesh missing/nonfinite")
    local = np.array([(x, y, z) for x in (-state.length/2, state.length/2)
                      for y in (-state.width/2, state.width/2)
                      for z in (0., state.height)])
    expected = local @ _rotation(state.yaw).T + (state.x, state.y, state.z)
    d = np.linalg.norm(pts[:, None, :]-expected[None, :, :], axis=2)
    need(np.max(np.min(d, axis=0)) <= TOL and np.max(np.min(d, axis=1)) <= TOL,
         "Native shape is not the declared rectangular prism")
    volume = abs(float(ifcopenshell.util.shape.get_volume(shape.geometry)))
    target = state.length * state.width * state.height
    need(abs(volume-target) <= max(1e-9, target*1e-6), "Native solid volume mismatch")


def _closure(model, product, roots, barriers):
    """Only owned mutable geometry is traversed; context/parent are barriers."""
    owned = {}
    stack = list(roots)
    while stack:
        entity = stack.pop()
        if entity is None or entity.id() in barriers or entity.id() in owned:
            continue
        need(entity.id() > 0 and not entity.is_a("IfcRoot"), "Unexpected root inside geometry")
        owned[entity.id()] = entity
        for attr in entity:
            values = attr if isinstance(attr, tuple) else (attr,)
            for v in values:
                if isinstance(v, ifcopenshell.entity_instance) and v.id():
                    stack.append(v)
    allowed = set(owned) | {product.id()}
    need(all({p.id() for p in model.get_inverse(e)} <= allowed for e in owned.values()),
         "Geometry resources shared with an external entity")
    return owned


def _profile(profile):
    if profile.is_a() == "IfcRectangleProfileDef":
        pos = profile.Position
        if pos is None:
            center = np.zeros(2)
        else:
            mat = ifcopenshell.util.placement.get_axis2placement(pos)
            need(np.allclose(mat[:3, :3], np.eye(3), atol=EPS, rtol=0),
                 "Rotated profile is outside scope")
            center = np.asarray(mat[:2, 3], dtype=float)
        return center, float(profile.XDim), float(profile.YDim), None, None
    need(profile.is_a() == "IfcArbitraryClosedProfileDef", "Unsupported solid profile")
    curve = profile.OuterCurve
    if curve.is_a() == "IfcIndexedPolyCurve":
        need(curve.Segments is None and curve.SelfIntersect is not True
             and curve.Points.is_a("IfcCartesianPointList2D"), "Unsupported indexed curve")
        pts = np.asarray(curve.Points.CoordList, dtype=float)
        storage = curve.Points
    else:
        need(curve.is_a() == "IfcPolyline", "Unsupported profile curve")
        pts = np.asarray([p.Coordinates for p in curve.Points], dtype=float)
        storage = curve
    need(pts.shape == (5, 2) and np.isfinite(pts).all() and np.array_equal(pts[0], pts[-1]),
         "Require closed four-corner planar profile")
    lo, hi = pts[:4].min(axis=0), pts[:4].max(axis=0)
    need(np.all(hi-lo > 0), "Degenerate rectangle")
    corners = {(lo[0], lo[1]), (lo[0], hi[1]), (hi[0], lo[1]), (hi[0], hi[1])}
    need({tuple(p) for p in pts[:4]} == corners
         and all(np.count_nonzero(pts[i+1]-pts[i]) == 1 for i in range(4)),
         "Not a simple axis-aligned local rectangle")
    return (lo+hi)/2, float(hi[0]-lo[0]), float(hi[1]-lo[1]), storage, pts


def _project_product(model, product, scale, storeys, context):
    need(product.is_a() in KINDS, "Class not managed")
    relations = list(model.get_inverse(product))
    need(len(relations) == 1 and relations[0].is_a("IfcRelContainedInSpatialStructure"),
         "Product has non-containment dependencies or no single containment")
    relation = relations[0]
    storey = relation.RelatingStructure
    need(storey.GlobalId in storeys and product in relation.RelatedElements,
         "Unsupported containment")
    placement = product.ObjectPlacement
    need(placement is not None and placement.is_a("IfcLocalPlacement")
         and (placement.PlacementRelTo is None or placement.PlacementRelTo == storey.ObjectPlacement),
         "Unsupported placement parent")
    need(placement.RelativePlacement.is_a("IfcAxis2Placement3D"), "Unsupported relative placement")
    rep = product.Representation
    need(rep is not None and rep.is_a("IfcProductDefinitionShape") and len(rep.Representations) == 1,
         "Require one body representation")
    body = rep.Representations[0]
    need(body.is_a("IfcShapeRepresentation") and body.ContextOfItems == context
         and body.RepresentationIdentifier == "Body" and body.RepresentationType == "SweptSolid"
         and len(body.Items) == 1, "Unsupported body representation")
    solid = body.Items[0]
    need(solid.is_a() == "IfcExtrudedAreaSolid"
         and np.allclose(solid.ExtrudedDirection.DirectionRatios, (0.,0.,1.), atol=EPS, rtol=0),
         "Require vertical extrusion")
    sframe = np.eye(4) if solid.Position is None else ifcopenshell.util.placement.get_axis2placement(solid.Position)
    need(np.allclose(sframe[:3,:3], np.eye(3), atol=EPS, rtol=0), "Rotated swept-area frame")
    profile = solid.SweptArea
    need(profile.ProfileType == "AREA", "Non-area profile")
    center, l, w, storage, points = _profile(profile)
    local = np.asarray(sframe[:3,3], dtype=float) + (center[0], center[1], 0.)
    matrix = _matrix(placement)
    parent = placement.PlacementRelTo
    _matrix(parent)
    barriers = {context.id()} | ({parent.id()} if parent else set())
    owned = _closure(model, product, (rep, placement), barriers)
    world = (matrix[:3,:3] @ local + matrix[:3,3]) * scale
    yaw = _yaw(math.degrees(math.atan2(matrix[1,0], matrix[0,0])))
    state = Solid(product.GlobalId, product.is_a(), storey.GlobalId, product.Name,
                  *map(float, world), yaw, l*scale, w*scale, float(solid.Depth)*scale)
    _check_mesh(product, state)
    return state, {"product": product, "solid": solid, "profile": profile,
                   "storage": storage, "points": points, "center": center,
                   "local_center": local, "owned": owned, "placement": placement}


def _load(source, source_sha):
    source = Path(source)
    need(source.is_file() and not source.is_symlink() and 0 < source.stat().st_size <= MAX_BYTES
         and isinstance(source_sha, str) and re.fullmatch(r"[a-f0-9]{64}", source_sha)
         and digest(source) == source_sha, "Immutable IFC source binding failed")
    model = ifcopenshell.open(str(source))
    _validate(model)
    scale = float(ifcopenshell.util.unit.calculate_unit_scale(model))
    need(scale in (1., .001), "Only metre and millimetre units supported")
    contexts = [e for e in model.by_type("IfcGeometricRepresentationSubContext")
                if e.ContextIdentifier == "Body" and e.TargetView == "MODEL_VIEW"]
    need(len(contexts) == 1, "Require one unambiguous native Body context")
    context = contexts[0]
    storeys = {}
    for storey in model.by_type("IfcBuildingStorey"):
        try:
            _matrix(storey.ObjectPlacement)
            need(len(storey.ContainsElements) <= 1, "Ambiguous storey containment")
        except (RectangularStateError, RuntimeError, ValueError):
            continue
        storeys[storey.GlobalId] = storey
    need(storeys, "No eligible storey")
    state, handles, opaque = {}, {}, {}
    for p in sorted(model.by_type("IfcElement"), key=lambda e: e.GlobalId):
        try:
            row, info = _project_product(model, p, scale, storeys, context)
        except (RectangularStateError, RuntimeError, ValueError, TypeError, AttributeError, IndexError) as exc:
            opaque[p.GlobalId] = (p.is_a(), p.Name, str(exc)[:160])
            continue
        state[row.guid], handles[row.guid] = row, info
    need(len(state)+len(opaque)+len(storeys) <= MAX_ROWS, "Projection roster quota")
    need(digest(source) == source_sha, "Source changed during projection")
    return model, scale, context, storeys, state, handles, opaque


def _document(model, storeys, state, opaque, source_sha):
    root = etree.Element(Q+"BuildingState", nsmap={None:NS}, attrib={
        "version":"1", "sourceSha256":source_sha, "schema":model.schema_identifier,
        "coordinates":"world-metres", "anchor":"bottom-centre", "yawUnit":"degree",
        "scope":"independent-rectangular-extrusions"})
    ss = etree.SubElement(root,Q+"Storeys")
    for guid, e in sorted(storeys.items()):
        a = {"ifcGuid":guid}
        if e.Name is not None:
            a["name"] = e.Name
        etree.SubElement(ss,Q+"Storey",attrib=a)
    os = etree.SubElement(root,Q+"OpaqueElements")
    for guid, (kind, name, reason) in sorted(opaque.items()):
        a = {"ifcGuid":guid,"kind":kind,"reason":reason}
        if name is not None:
            a["name"] = name
        etree.SubElement(os,Q+"Opaque",attrib=a)
    elems = etree.SubElement(root,Q+"Solids")
    for row in state.values():
        etree.SubElement(elems,Q+"Solid",attrib=row.attrs())
    need(len(encode(root)) <= MAX_XML, "Projected XML exceeds quota")
    return root


def project_rectangular_state(source, *, source_sha):
    model, scale, context, storeys, state, handles, opaque = _load(source,source_sha)
    return encode(_document(model,storeys,state,opaque,source_sha))


def _parse(raw, baseline):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_XML, "Invalid XML size")
    need(not any(t in raw.upper() for t in (b"<!DOCTYPE",b"<!ENTITY",b"<![")),
         "DTD/entities forbidden")
    try:
        raw.decode("utf8", "strict")
        root = etree.fromstring(raw, etree.XMLParser(resolve_entities=False,load_dtd=False,
                                                     no_network=True,huge_tree=False,recover=False))
    except (UnicodeError, etree.XMLSyntaxError) as exc:
        raise RectangularStateError("Invalid UTF-8 XML") from exc
    need(root.getroottree().docinfo.encoding.upper().replace("-","") == "UTF8"
         and not root.getroottree().docinfo.doctype and root.getprevious() is None
         and root.getnext() is None, "Unexpected XML metadata")
    need(root.tag == baseline.tag and dict(root.attrib) == dict(baseline.attrib)
         and [x.tag for x in root] == [Q+"Storeys",Q+"OpaqueElements",Q+"Solids"],
         "Immutable root or section structure changed")
    def plain(node):
        return not (node.text or "").strip() and not (node.tail or "").strip()
    need(plain(root) and all(not n.attrib and plain(n) for n in root),
         "Unexpected section data")
    for current, original in zip(root[:2],baseline[:2]):
        need(all(len(n)==0 and plain(n) and n.tag == (Q+"Storey" if current.tag == Q+"Storeys" else Q+"Opaque")
                 for n in current), "Invalid immutable context record")
        def key(n): return tuple(sorted(n.attrib.items()))
        need(sorted(map(key,current)) == sorted(map(key,original)), "Immutable context changed")
    out = {}
    need(len(root[2]) <= MAX_ROWS, "Final solid roster quota")
    required = {"ifcGuid","kind","storeyGuid",*FLOAT_FIELDS}
    for n in root[2]:
        need(n.tag == Q+"Solid" and len(n)==0 and plain(n)
             and required <= set(n.attrib) <= required | {"name"}, "Invalid solid record")
        try:
            fields = {k:float(n.get(k)) for k in FLOAT_FIELDS}
        except ValueError as exc:
            raise RectangularStateError("Invalid numeric field") from exc
        fields["yaw"] = _yaw(fields["yaw"])
        row = Solid(n.get("ifcGuid"),n.get("kind"),n.get("storeyGuid"),n.get("name"),**fields)
        need(row.guid not in out, "Duplicate solid GUID")
        out[row.guid] = row
    return out


def _relative(row, local, scale, parent):
    world = np.eye(4)
    world[:3,:3] = _rotation(row.yaw)
    world[:3,3] = np.array([row.x,row.y,row.z])/scale-world[:3,:3]@local
    return _upright(np.linalg.solve(_matrix(parent),world))


def _new_placement(model, row, local, scale, parent):
    m = _relative(row,local,scale,parent)
    point = model.createIfcCartesianPoint(tuple(map(float,m[:3,3])))
    direction = model.createIfcDirection(tuple(map(float,m[:3,0])))
    axis = model.createIfcAxis2Placement3D(point,None,direction)
    return model.createIfcLocalPlacement(parent,axis)


def _update(model, before, after, info, storeys, scale):
    product = info["product"]
    if before.name != after.name:
        product.Name = after.name
    if _same_geometry(before,after) and before.storey == after.storey:
        return
    solid, profile = info["solid"], info["profile"]
    l, w = after.length/scale, after.width/scale
    if abs(before.length-after.length)>EPS or abs(before.width-after.width)>EPS:
        if profile.is_a() == "IfcRectangleProfileDef":
            profile.XDim, profile.YDim = l,w
        else:
            pts = info["points"]
            center = info["center"]
            new = center + (pts-center)*np.array([after.length/before.length,after.width/before.width])
            rows = [tuple(map(float,p)) for p in new]
            storage = info["storage"]
            if storage.is_a("IfcCartesianPointList2D"):
                storage.CoordList = tuple(rows)
            else:
                # Repeated closing point may be the same native entity.
                for point, coords in zip(storage.Points,rows):
                    point.Coordinates = coords
    if abs(before.height-after.height)>EPS:
        solid.Depth = after.height/scale
    placement = info["placement"]
    parent = placement.PlacementRelTo if before.storey==after.storey else storeys[after.storey].ObjectPlacement
    if (before.storey != after.storey or
        any(abs(getattr(before,k)-getattr(after,k))>EPS for k in ("x","y","z"))
        or abs(_yaw(before.yaw-after.yaw))>EPS):
        mat = _relative(after,info["local_center"],scale,parent)
        placement.PlacementRelTo = parent
        axis = placement.RelativePlacement
        axis.Location.Coordinates = tuple(map(float,mat[:3,3]))
        direction = tuple(map(float,mat[:3,0]))
        if axis.RefDirection is None:
            axis.RefDirection = model.createIfcDirection(direction)
        else:
            axis.RefDirection.DirectionRatios = direction


def _create(model,row,storeys,context,scale):
    profile = model.create_entity("IfcRectangleProfileDef",ProfileType="AREA",
                                  XDim=row.length/scale,YDim=row.width/scale)
    origin = model.createIfcCartesianPoint((0.,0.,0.))
    frame = model.createIfcAxis2Placement3D(origin,None,None)
    solid = model.create_entity("IfcExtrudedAreaSolid",SweptArea=profile,Position=frame,
                                ExtrudedDirection=model.createIfcDirection((0.,0.,1.)),Depth=row.height/scale)
    body = model.create_entity("IfcShapeRepresentation",ContextOfItems=context,
                              RepresentationIdentifier="Body",RepresentationType="SweptSolid",Items=[solid])
    rep = model.create_entity("IfcProductDefinitionShape",Representations=[body])
    placement = _new_placement(model,row,np.zeros(3),scale,storeys[row.storey].ObjectPlacement)
    return model.create_entity(row.kind,GlobalId=row.guid,Name=row.name,
                               ObjectPlacement=placement,Representation=rep)


def compile_rectangular_state(source, raw, destination, *, source_sha):
    """Compile one complete declarative state transaction; never overwrite."""
    source, destination = Path(source),Path(destination)
    need(destination.parent.is_dir() and not destination.parent.is_symlink()
         and not destination.exists() and not destination.is_symlink()
         and destination.resolve()!=source.resolve(), "Fresh destination required")
    model,scale,context,storeys,before,handles,opaque = _load(source,source_sha)
    final = _parse(raw,_document(model,storeys,before,opaque,source_sha))
    need(len(final)+len(opaque)+len(storeys) <= MAX_ROWS, "Final combined roster quota")
    original = _records(model)
    root_guids = {e.GlobalId for e in model.by_type("IfcRoot")}
    create = set(final)-set(before)
    delete = set(before)-set(final)
    retained = set(before)&set(final)
    need(not create&root_guids, "New GUID collides with opaque/native root")
    need(all(row.storey in storeys for row in final.values()), "Unknown storey")
    need(all(before[g].kind==final[g].kind for g in retained), "Existing class is immutable")
    changed = {g for g in retained if before[g].name != final[g].name or
               before[g].storey != final[g].storey or not _same_geometry(before[g],final[g])}
    products = {g:handles[g]["product"] for g in retained}
    mutable, removed = set(),set()
    # All dependency closures were proven exclusive; every other original record is protected.
    for g in sorted(changed):
        h = handles[g]
        mutable.update(h["owned"])
        mutable.add(h["product"].id())
        _update(model,before[g],final[g],h,storeys,scale)
    for g in sorted(create):
        products[g] = _create(model,final[g],storeys,context,scale)
    # Reconcile containment from the complete final roster in one pass, preserving
    # original order of surviving memberships and retaining all opaque products.
    for sg, storey in sorted(storeys.items()):
        relations = list(storey.ContainsElements)
        relation = relations[0] if relations else None
        old = list(relation.RelatedElements) if relation else []
        members = [p for p in old if p.GlobalId not in before or
                   (p.GlobalId in final and final[p.GlobalId].storey==sg)]
        known = {p.GlobalId for p in members}
        members.extend(products[g] for g in sorted(final) if final[g].storey==sg and g not in known)
        if members == old:
            continue
        if relation is not None:
            mutable.add(relation.id())
            if members:
                relation.RelatedElements = tuple(members)
            else:
                removed.add(relation.id())
                model.remove(relation)
        elif members:
            guid = ifcopenshell.guid.compress(uuid.uuid5(uuid.NAMESPACE_URL,
                       "bim-markup-bench:containment:"+source_sha+":"+sg).hex)
            need(guid not in root_guids and guid not in final, "Generated containment GUID collision")
            model.create_entity("IfcRelContainedInSpatialStructure",GlobalId=guid,
                                RelatingStructure=storey,RelatedElements=members)
    for g in sorted(delete):
        h = handles[g]
        ids = set(h["owned"]) | {h["product"].id()}
        removed.update(ids)
        mutable.update(ids)
        # Remove references only inside the exclusive graph; protected record
        # verification below detects any unexpected native cleanup.
        model.remove(h["product"])
        for eid in sorted(h["owned"],reverse=True):
            model.remove(h["owned"][eid])
    current = _records(model)
    need(all(current.get(i)==v for i,v in original.items() if i not in mutable),
         "Protected native record changed")
    need(all(i not in current for i in removed), "Deleted native resource survived")
    _validate(model)
    expected = _records(model)
    schema = model.schema_identifier
    def writer(path):
        model.write(str(path))
    def validator(path):
        need(path.stat().st_size <= MAX_BYTES, "Native result exceeds source byte quota")
        reopened = ifcopenshell.open(str(path))
        _validate(reopened)
        need(reopened.schema_identifier==schema and _records(reopened)==expected,
             "Native writer roundtrip changed graph")
        for g,row in final.items():
            p = reopened.by_guid(g)
            need(p.is_a()==row.kind and p.Name==row.name
                 and len(p.ContainedInStructure)==1
                 and p.ContainedInStructure[0].RelatingStructure.GlobalId==row.storey,
                 "Native identity/containment mismatch")
            _check_mesh(p,row)
        present = {p.GlobalId for p in reopened.by_type("IfcRoot")}
        need(not delete&present, "Deleted product survived native reopen")
        need(digest(source)==source_sha, "Immutable source changed before publish")
    stage_and_commit(destination,writer,validator)
    return {"version":"1","created":len(create),"updated":len(changed),"deleted":len(delete),
            "managed_before":len(before),"managed_after":len(final),"opaque":len(opaque),
            "protected_native_records":len(original)-len(mutable),
            "native_schema_validation_passed":True,"result_sha256":digest(destination),
            "model_launch_allowed":False}
