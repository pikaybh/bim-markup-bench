"""Source-only physical move check of the frozen V2 full-graph route.

Uses self-authored, historically exposed IFC4 fixtures. No model or benchmark
evaluation, no external source acquisition and no change to a frozen engine.
"""
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import numpy as np
from lxml import etree
from src.runtime import standalone_ifc_graph as graph
from src.runtime.standalone_object_graph import export_object_source
from src.runtime.external_source_delta import compile_external_object_graph
from tools.bibimbap_v066_ifc4_window_synthetic_host import write_fresh
from audit_ifc4_frozen_routes import PINS, require, rejected

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def vertices(entity):
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    shape = ifcopenshell.geom.create_shape(settings, entity)
    xyz = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
    require(len(xyz) > 0 and np.isfinite(xyz).all(), "missing geometry")
    return xyz

def bounds(entity):
    xyz = vertices(entity)
    return np.stack((xyz.min(axis=0), xyz.max(axis=0)))

def audit():
    for name, expected in PINS.items():
        require(sha((ROOT / name).read_bytes()) == expected, name)
    manifest = json.loads((ROOT / "manifests/external_bim_edit_development_v2.json").read_bytes())
    for name, expected in manifest["engine_sha256"].items():
        require(sha((ROOT / name).read_bytes()) == expected, name)
    source_audit = json.loads((ROOT / "docs/manuscript/ifc4_route_audit_20261205.json").read_bytes())
    expected_sources = {r["fixture"]: r["source_sha256"] for r in source_audit["rows"]}
    rows = []
    with TemporaryDirectory(prefix="ifc4-v2-physical-") as tmp:
        d = Path(tmp)
        for unit in ("metre", "millimetre"):
            for axis in ("X", "Y"):
                tag = unit + "-" + axis
                source = write_fresh(d / (tag + ".ifc"), unit=unit, axis=axis)
                original = source.read_bytes()
                source_sha = sha(original)
                require(source_sha == expected_sources[tag], "source fingerprint changed")
                f = ifcopenshell.open(str(source))
                scale = float(ifcopenshell.util.unit.calculate_unit_scale(f))
                openings = sorted(f.by_type("IfcOpeningElement"), key=lambda x: x.id())
                opening = openings[0]
                fillings = [r.RelatedBuildingElement for r in f.by_type("IfcRelFillsElement")
                            if r.RelatingOpeningElement.id() == opening.id()]
                require(len(fillings) == 1, "ambiguous target filling")
                window = fillings[0]
                require(window.ObjectPlacement.PlacementRelTo.id() == opening.ObjectPlacement.id(),
                        "fixture dependency missing")
                other_windows = [x for x in f.by_type("IfcWindow") if x.id() != window.id()]
                untouched = other_windows + openings[1:] + f.by_type("IfcSlab")
                before = {x.id(): bounds(x) for x in [opening, window] + untouched}
                direction = np.asarray(ifcopenshell.util.placement.get_local_placement(
                    opening.ObjectPlacement.PlacementRelTo)[:3, 0], dtype=float)
                expected_delta = direction * 0.25
                raw = export_object_source(source)
                doc = etree.fromstring(raw)
                node = doc.find(graph.Q + "Objects/" + graph.Q + "Opening[@id='" + str(opening.id()) + "']")
                require(node is not None, "opening missing from object graph")
                xyz = json.loads(node.get("localOrigin"))
                location = opening.ObjectPlacement.RelativePlacement.Location
                require(tuple(xyz) == tuple(location.Coordinates), "lifted coordinates mismatch")
                xyz[0] += 0.25 / scale
                node.set("localOrigin", json.dumps(xyz, separators=(",", ":")))
                edited = etree.tostring(doc, encoding="utf-8", xml_declaration=True)
                output = d / (tag + "-move.ifc")
                result = compile_external_object_graph(
                    edited, output, trusted_source=source, source_sha256=source_sha)
                require(result["native_schema_validation_passed"], "native validation failed")
                location.Coordinates = tuple(xyz)
                actual = ifcopenshell.open(str(output))
                require(graph.export_model(actual) == graph.export_model(f), "expected graph mismatch")
                require(actual.schema_identifier == "IFC4", "schema changed")
                require(float(ifcopenshell.util.unit.calculate_unit_scale(actual)) == scale, "unit changed")
                require(len(actual.by_type("IfcRelVoidsElement")) == 2 and
                        len(actual.by_type("IfcRelFillsElement")) == 2, "relationship drift")
                for x in [opening, window]:
                    delta = bounds(actual.by_id(x.id())) - before[x.id()]
                    require(np.allclose(delta, expected_delta, atol=1e-6, rtol=0),
                            "world-space shift mismatch")
                for x in untouched:
                    require(np.allclose(bounds(actual.by_id(x.id())), before[x.id()],
                                        atol=1e-6, rtol=0), "unrelated geometry changed")
                # Negative candidate: invalid value type must fail without committing IFC.
                bad = etree.fromstring(edited)
                bad_node = bad.find(graph.Q + "Objects/" + graph.Q + "Opening[@id='" + str(opening.id()) + "']")
                bad_node.set("localOrigin", '"invalid"')
                denied = d / (tag + "-bad.ifc")
                rejected(lambda: compile_external_object_graph(
                    etree.tostring(bad, encoding="utf-8", xml_declaration=True),
                    denied, trusted_source=source, source_sha256=source_sha),
                    graph.StandaloneGraphError, "Expected three finite native local coordinates")
                require(not denied.exists(), "rejected output committed")
                require(source.read_bytes() == original, "source modified")
                rows.append({
                    "fixture": tag, "source_sha256": source_sha,
                    "native_world_translation_m": [round(float(v), 6) for v in expected_delta],
                    "expected_entity_graph_equal": True, "opening_and_filling_world_shift_pass": True,
                    "unrelated_product_bounds_unchanged": len(untouched),
                    "native_schema_validation_passed": True, "source_bytes_unchanged": True,
                    "invalid_local_origin_rejected_without_output": True,
                })
    return {"scope": "source-only synthetic physical edit, not a model trial or benchmark score",
            "native_outputs": len(rows), "negative_controls": len(rows),
            "provider_calls": 0, "external_ifc_downloads": 0,
            "benchmark_grades": 0, "current_protocol_launch_allowed": False,
            "rows": rows}

if __name__ == "__main__":
    path = ROOT / "docs/manuscript/ifc4_full_physical_move_20261205.json"
    content = (json.dumps(audit(), sort_keys=True, indent=2) + "\n").encode()
    if sys.argv[1:] == ["--check"]:
        require(path.read_bytes() == content, "physical report drift")
    elif not sys.argv[1:]:
        with path.open("xb") as f:
            f.write(content)
    else:
        raise SystemExit("Use --check or no flags")
    print("IFC4_FULL_PHYSICAL_MOVE_OK", sha(content))
    print(content.decode())
