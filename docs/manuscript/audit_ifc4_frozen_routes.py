"""Source-only compatibility audit, not a benchmark or model trial.

Run from repo root. Uses existing self-authored IFC4 fixtures and frozen V2
underlying routes; never constructs historical request inputs or reads GT.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import ifcopenshell
import ifcopenshell.util.unit
from lxml import etree
from src.runtime import standalone_ifc_graph as graph
from src.runtime import standalone_object_graph as objects
from src.runtime.external_source_delta import compile_external_object_graph
from src.runtime.managed_projected_state import project_managed_state
from src.runtime.ifc_projection import UnsupportedIFCGeometry
from src.evaluation.bim_edit_scorer import _validated_native_model
from tools.bibimbap_v066_ifc4_window_synthetic_host import write_fresh

PINS = {
    "reports/bibimbap_v066_synthetic_ifc4_DI_20261119.json": "40149f8f4f86f8e86421926d71d11ccdfb9bb0d99b573c943127395dcebcb378",
    "reports/bibimbap_v066_synthetic_ifc4_window_DI_20261119.json": "4d95bb260cd8203bf282b2a5fb7293760aa356ff9a234584f34d5324fdc02300",
    "reports/bibimbap_v066_zenodo_archive_steward_handoff_20261119.json": "f089801dd7131338bc3b45821d319424cbd6ba4dc28287f07346aaf5cd9ed631",
    "reports/g3_paper_evidence_synthesis_20261202.json": "e7a2303e4ec547d0ba695ef23b339c95069541af054a33dec95d146833a08275",
    "manifests/external_bim_edit_development_v2.json": "71d371e14789f35991a929ba43645536b957fd50849bd23258c800c5a598029e",
}


def digest(raw):
    return sha256(raw).hexdigest()


def require(ok, msg):
    if not ok:
        raise AssertionError(msg)


def rejected(fn, exc, expected):
    try:
        fn()
    except exc as error:
        require(expected in str(error), f"Unexpected rejection: {error}")
        return str(error)
    raise AssertionError("Unexpected admission")


def audit():
    for rel, expected in PINS.items():
        require(digest((ROOT / rel).read_bytes()) == expected, rel)
    manifest = json.loads((ROOT / "manifests/external_bim_edit_development_v2.json").read_bytes())
    for rel, expected in manifest["engine_sha256"].items():
        require(digest((ROOT / rel).read_bytes()) == expected, rel)
    rows = []
    with TemporaryDirectory(prefix="ifc4-source-only-") as temp:
        folder = Path(temp)
        for unit in ("metre", "millimetre"):
            for axis in ("X", "Y"):
                tag = unit + "-" + axis
                source = write_fresh(folder / (tag + ".ifc"), unit=unit, axis=axis)
                original = source.read_bytes()
                source_sha = digest(original)
                native = ifcopenshell.open(str(source))
                require(native.schema_identifier == "IFC4", "unexpected fixture schema")
                initial_graph = graph.export_model(native)
                raw = objects.export_object_source(source)
                no_op = folder / (tag + "-noop.ifc")
                no_op_result = compile_external_object_graph(
                    raw, no_op, trusted_source=source, source_sha256=source_sha)
                require(no_op_result["native_schema_validation_passed"], "native validation")
                require(graph.export_model(ifcopenshell.open(str(no_op))) == initial_graph,
                        "no-op explicit entity graph drift")
                wall, = native.by_type("IfcWall")
                target = etree.fromstring(raw)
                node = target.find(graph.Q + "Objects/" + graph.Q + "Wall[@id='" + str(wall.id()) + "']")
                require(node is not None, "fixture wall not in graph")
                # One generic metadata edit, not an LLM or physical-edit score.
                new_name = "Source-only compatibility control"
                node.set("Name", "s:" + new_name)
                edited = etree.tostring(target, encoding="utf-8", xml_declaration=True)
                output = folder / (tag + "-edited.ifc")
                result = compile_external_object_graph(
                    edited, output, trusted_source=source, source_sha256=source_sha)
                require(result["native_schema_validation_passed"], "edited native validation")
                wall.Name = new_name
                actual = ifcopenshell.open(str(output))
                require(graph.export_model(actual) == graph.export_model(native),
                        "attribute edit differs from independent native state")
                require(actual.schema_identifier == "IFC4", "schema drift")
                require(ifcopenshell.util.unit.calculate_unit_scale(actual) ==
                        ifcopenshell.util.unit.calculate_unit_scale(native), "unit drift")
                require(len(actual.by_type("IfcRelVoidsElement")) ==
                        len(actual.by_type("IfcRelFillsElement")) == 2, "host relationship drift")
                denied = folder / (tag + "-denied.ifc")
                wrong_hash = rejected(lambda: compile_external_object_graph(
                    raw, denied, trusted_source=source, source_sha256="0" * 64),
                    graph.StandaloneGraphError, "Original source SHA mismatch")
                require(not denied.exists(), "rejected output was committed")
                managed = rejected(lambda: project_managed_state(source, source_sha=source_sha),
                                   UnsupportedIFCGeometry, "IFC4X3 only")
                scorer = rejected(lambda: _validated_native_model(source),
                                  ValueError, "Current scorer requires IFC4X3")
                require(source.read_bytes() == original, "source byte drift")
                rows.append({
                    "fixture": tag, "source_sha256": source_sha, "schema": "IFC4",
                    "unit_scale": ifcopenshell.util.unit.calculate_unit_scale(native),
                    "source_bytes": len(original), "object_graph_bytes": len(raw),
                    "full_noop_exact_entity_graph": True,
                    "full_metadata_edit_exact_expected_graph": True,
                    "source_preserved": True,
                    "wrong_source_hash_rejected": wrong_hash,
                    "managed_projection_rejected": managed,
                    "scorer_native_input_rejected": scorer,
                })
    for rel, expected in PINS.items():
        require(digest((ROOT / rel).read_bytes()) == expected, rel)
    return {
        "scope": "existing self-authored engineering fixtures; not independent sources or a model trial",
        "frozen_pins": PINS,
        "v2_engine_file_pins_verified": len(manifest["engine_sha256"]),
        "rows": rows,
        "native_full_outputs": 2 * len(rows),
        "negative_admission_checks": 3 * len(rows),
        "provider_calls": 0,
        "external_ifc_downloads": 0,
        "benchmark_grades": 0,
        "current_protocol_launch_allowed": False,
    }


if __name__ == "__main__":
    report = ROOT / "docs/manuscript/ifc4_route_audit_20261205.json"
    raw = (json.dumps(audit(), ensure_ascii=True, indent=2, sort_keys=True) + "\n").encode("utf8")
    if sys.argv[1:] == ["--check"]:
        require(report.read_bytes() == raw, "source-only report drift")
    elif not sys.argv[1:]:
        with report.open("xb") as f:
            f.write(raw)
    else:
        raise SystemExit("Use --check or no flags")
    print("IFC4_ROUTE_AUDIT_OK", digest(raw))
    print(raw.decode("utf8"))
