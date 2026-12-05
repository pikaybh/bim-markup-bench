"""Prospective IFC4 update-only managed state (not frozen V2 or a scorer).

The model-facing XML is a complete roster of permitted final attributes.
All other records remain in the immutable source; trusted host expands the
state into the exact object graph. No task ID, target answer or authoring API
is exposed. Supported: existing wall names; along-axis move of a uniquely
hosted opening/window pair on an axis-aligned straight wall. No create/delete.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import math
import os
import re

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.placement
import ifcopenshell.util.unit
from lxml import etree
import numpy as np

from src.runtime import standalone_ifc_graph as graph
from src.runtime.standalone_object_graph import export_object_source
from src.runtime.external_source_delta import compile_external_object_graph

NS = "urn:bim-markup-bench:prospective:ifc4-managed-attributes:v1"
Q = "{" + NS + "}"
MAX_BYTES = 32768
MAX_ROWS = 512
TOL = 1e-6


class IFC4ManagedError(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise IFC4ManagedError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(root):
    return etree.tostring(root, encoding="utf-8", xml_declaration=True)


def _bounds(entity):
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    shape = ifcopenshell.geom.create_shape(settings, entity)
    pts = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
    need(len(pts) > 0 and np.isfinite(pts).all(), "Invalid native mesh")
    return np.stack((pts.min(axis=0), pts.max(axis=0)))


def _name(value):
    return (isinstance(value, str) and 0 < len(value) <= 255
            and all(ord(c) >= 32 and ord(c) != 127 for c in value))


def _hosted(model, opening, nodes, scale):
    """Return conservative eligibility and dependency evidence, or refuse."""
    need(len(opening.VoidsElements) == len(opening.HasFillings) == 1,
         "Opening needs unique host and filling")
    wall = opening.VoidsElements[0].RelatingBuildingElement
    win = opening.HasFillings[0].RelatedBuildingElement
    need(wall.is_a("IfcWall") and win.is_a("IfcWindow")
         and len(win.FillsVoids) == 1, "Unsupported hosted assembly")
    op = opening.ObjectPlacement
    wp = win.ObjectPlacement
    hp = wall.ObjectPlacement
    need(op is not None and wp is not None and hp is not None
         and all(p.is_a("IfcLocalPlacement") for p in (op, wp, hp))
         and op.PlacementRelTo == hp and wp.PlacementRelTo == op,
         "Unsupported placement hierarchy")
    need({e.id() for e in model.get_inverse(op)} == {opening.id(), wp.id()}
         and {e.id() for e in model.get_inverse(wp)} == {win.id()},
         "Shared or additional dependent placements")
    node = nodes.get(opening.GlobalId)
    hn = nodes.get(wall.GlobalId)
    need(node is not None and "localOrigin" in node.attrib
         and hn is not None and "extrusionDepth" in hn.attrib,
         "No supported exclusive placement or straight host extrusion")
    origin = json.loads(node.get("localOrigin"))
    need(len(origin) == 3 and all(type(v) is float and math.isfinite(v) for v in origin),
         "Invalid lifted coordinates")
    mat = ifcopenshell.util.placement.get_local_placement(hp)
    direction = np.asarray(mat[:3, 0], dtype=float)
    idx = int(np.argmax(np.abs(direction)))
    expected = np.zeros(3)
    expected[idx] = np.sign(direction[idx])
    need(idx in (0, 1) and np.allclose(direction, expected, atol=TOL, rtol=0),
         "Only horizontal world-axis-aligned host supported")
    host_box = _bounds(wall)
    opening_box = _bounds(opening)
    win_box = _bounds(win)
    others = []
    for rel in wall.HasOpenings:
        other = rel.RelatedOpeningElement
        if other.id() != opening.id():
            others.append(_bounds(other))
    need(opening_box[0, idx] >= host_box[0, idx] - TOL
         and opening_box[1, idx] <= host_box[1, idx] + TOL,
         "Original opening outside longitudinal host range")
    return {"origin": origin, "direction": expected, "axis": idx,
            "opening": opening, "window": win, "wall": wall, "others": others,
            "opening_box": opening_box, "window_box": win_box,
            "host_box": host_box, "scale": scale}


def _baseline(source, source_sha):
    source = Path(source)
    need(source.is_file() and not source.is_symlink()
         and re.fullmatch(r"[0-9a-f]{64}", source_sha) is not None
         and digest(source.read_bytes()) == source_sha, "Immutable source digest mismatch")
    model = ifcopenshell.open(str(source))
    need(model.schema_identifier == "IFC4", "This prospective route requires exact IFC4")
    scale = float(ifcopenshell.util.unit.calculate_unit_scale(model))
    need(scale in (1.0, 0.001), "Unsupported length unit")
    full = export_object_source(source)
    native = etree.fromstring(full)
    nodes = {}
    for item in native.find(graph.Q + "Objects"):
        key = item.get("GlobalId", "")
        need(key.startswith("s:") and re.fullmatch(r"[0-9A-Za-z_$]{22}", key[2:])
             and key[2:] not in nodes, "Invalid or duplicate object GUID")
        nodes[key[2:]] = item
    roster = {}
    hosted = {}
    for key, item in sorted(nodes.items()):
        kind = item.tag.split("}")[-1]
        if kind == "Wall" and item.get("Name", "").startswith("s:") and _name(item.get("Name")[2:]):
            roster[key] = {"ifcGuid": key, "kind": "Wall", "name": item.get("Name")[2:]}
        if kind == "Opening":
            try:
                info = _hosted(model, model.by_guid(key), nodes, scale)
            except (IFC4ManagedError, RuntimeError):
                # Outside the declared managed geometry boundary; stays opaque.
                continue
            hosted[key] = info
            roster[key] = {"ifcGuid": key, "kind": "Opening",
                           "localXMetres": repr(info["origin"][0] * scale)}
    need(0 < len(roster) <= MAX_ROWS, "Empty or oversized managed roster")
    root = etree.Element(Q + "ManagedState", nsmap={None: NS}, attrib={
        "version": "1", "sourceSha256": source_sha, "sourceGraphSha256": digest(full),
        "schema": "IFC4", "coordinateUnit": "metre", "coordinateFrame": "host-local-X",
        "scope": "existing-wall-name-and-hosted-opening-x-update-only"})
    for key in sorted(roster):
        etree.SubElement(root, Q + "Object", attrib=roster[key])
    need(digest(source.read_bytes()) == source_sha, "Source changed during projection")
    need(len(encode(root)) <= MAX_BYTES, "Managed state exceeds byte limit")
    return root, native, nodes, hosted


def project_ifc4_managed_attributes(source: Path, *, source_sha: str) -> bytes:
    """Return the complete permitted source-relative final attribute roster."""
    return encode(_baseline(source, source_sha)[0])


def _parse(raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "Invalid XML length")
    need(not any(x in raw.upper() for x in (b"<!DOCTYPE", b"<!ENTITY", b"<![")),
         "DTD/entity/conditional content forbidden")
    try:
        raw.decode("utf8", "strict")
        root = etree.fromstring(raw, parser=etree.XMLParser(
            resolve_entities=False, load_dtd=False, no_network=True,
            huge_tree=False, recover=False))
    except (UnicodeError, etree.XMLSyntaxError) as exc:
        raise IFC4ManagedError("Invalid UTF-8 XML") from exc
    need(root.getroottree().docinfo.encoding.upper().replace("-", "") == "UTF8"
         and not root.getroottree().docinfo.doctype
         and root.getprevious() is None and root.getnext() is None,
         "Unexpected document metadata")
    need(root.tag == Q + "ManagedState" and len(root) <= MAX_ROWS
         and not (root.text or "").strip() and not (root.tail or "").strip(),
         "Invalid managed document")
    result = {}
    for item in root:
        need(item.tag == Q + "Object" and len(item) == 0
             and not (item.text or "").strip() and not (item.tail or "").strip(),
             "Only final-state object records allowed")
        key = item.get("ifcGuid")
        need(key is not None and key not in result, "Duplicate/missing GUID")
        result[key] = dict(item.attrib)
    return root, result


def _check_move(info, new_x):
    old = info["origin"][0] * info["scale"]
    delta = new_x - old
    need(math.isfinite(delta) and abs(delta) <= 1.0, "Move exceeds prospective 1 m bound")
    shift = info["direction"] * delta
    box = info["opening_box"] + shift
    idx = info["axis"]
    host = info["host_box"]
    need(box[0, idx] >= host[0, idx] - TOL and box[1, idx] <= host[1, idx] + TOL,
         "Opening exits longitudinal host range")
    for other in info["others"]:
        # Conservatively refuse any overlap on the longitudinal axis.
        need(box[1, idx] <= other[0, idx] + TOL or box[0, idx] >= other[1, idx] - TOL,
             "Opening overlaps another opening longitudinally")
    return shift


def compile_ifc4_managed_attributes(source: Path, raw: bytes, destination: Path, *, source_sha: str):
    """Trusted host only. Atomic publish after native and scope checks."""
    source, dest = Path(source), Path(destination)
    need(dest.parent.is_dir() and not dest.parent.is_symlink()
         and not dest.exists() and not dest.is_symlink()
         and dest.resolve() != source.resolve(), "Fresh result path required")
    expected, full, nodes, hosted = _baseline(source, source_sha)
    final_root, final = _parse(raw)
    initial = {n.get("ifcGuid"): dict(n.attrib) for n in expected}
    need(dict(final_root.attrib) == dict(expected.attrib), "Source/schema/graph binding changed")
    need(set(final) == set(initial), "Create/delete or missing/extra GUID not supported")
    changes = []
    for key, before in initial.items():
        after = final[key]
        need(set(after) == set(before) and after["kind"] == before["kind"],
             "Immutable object kind or field inventory changed")
        field = "name" if before["kind"] == "Wall" else "localXMetres"
        if field == "name":
            need(_name(after[field]), "Invalid wall name")
            if after[field] != before[field]:
                nodes[key].set("Name", "s:" + after[field])
                changes.append((key, field, None))
        else:
            try:
                value = float(after[field])
            except ValueError as exc:
                raise IFC4ManagedError("Invalid local X value") from exc
            need(math.isfinite(value), "Nonfinite local X value")
            if value != float(before[field]):
                info = hosted[key]
                shift = _check_move(info, value)
                origin = list(info["origin"])
                origin[0] = value / info["scale"]
                nodes[key].set("localOrigin", json.dumps(origin, separators=(",", ":")))
                changes.append((key, field, shift))
    need(len(changes) <= 1, "Only one changed field per submission supported")
    edited = encode(full)
    with TemporaryDirectory(prefix=".ifc4-managed-", dir=dest.parent) as temp:
        staged = Path(temp) / "result.ifc"
        result = compile_external_object_graph(
            edited, staged, trusted_source=source, source_sha256=source_sha)
        need(result["native_schema_validation_passed"], "Prospective route requires clean native schema")
        reopened = ifcopenshell.open(str(staged))
        need(reopened.schema_identifier == "IFC4", "Native schema drift")
        for key, field, shift in changes:
            if field == "localXMetres":
                info = hosted[key]
                for name in ("opening", "window"):
                    entity = reopened.by_guid(info[name].GlobalId)
                    need(np.allclose(_bounds(entity), info[name + "_box"] + shift,
                                     atol=TOL, rtol=0), "Native dependent world movement mismatch")
        need(digest(source.read_bytes()) == source_sha, "Source changed before publish")
        os.link(staged, dest, follow_symlinks=False)
    return {"version": "1", "changed_fields": len(changes),
            "native_schema_validation_passed": True, "source_preserved": True,
            "result_sha256": digest(dest.read_bytes()), "model_launch_allowed": False}
