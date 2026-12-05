"""Bounded, arm-blind native IFC4 update checker. New prospective version.

No XML, compiler, candidate program, provider, or benchmark-reference access.
The private intent defines an expected native edit on a source clone. Exact
typed graph correspondence ignores STEP labels but not aggregate ordering or
alternative native encodings. It is a developer control, not a general scorer.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import math
import re

import ifcopenshell
import ifcopenshell.geom
import ifcopenshell.util.placement
import ifcopenshell.util.unit
import ifcopenshell.validate
import numpy as np

VERSION = "prospective-ifc4-update-spec-v1"
MAX_BYTES = 262144
MAX_ENTITIES = 512
MAX_SEARCH = 10000
TOL = 1e-6


class SourceBlocked(ValueError):
    pass


class CandidateRejected(ValueError):
    pass


class MatchingUnresolved(ValueError):
    pass


@dataclass(frozen=True)
class Intent:
    target_guid: str
    operation: str
    new_name: str | None = None
    world_delta_m: tuple[float, float, float] | None = None

    def __post_init__(self):
        if not isinstance(self.target_guid, str) or not re.fullmatch(r"[0-9A-Za-z_$]{22}", self.target_guid):
            raise ValueError("Invalid grader target GUID")
        if self.operation == "wall_name":
            if not isinstance(self.new_name, str) or not self.new_name.strip() or self.world_delta_m is not None:
                raise ValueError("Invalid rename intent")
        elif self.operation == "hosted_opening_translation":
            v = self.world_delta_m
            if (self.new_name is not None or type(v) is not tuple or len(v) != 3
                or not all(type(x) in (int, float) and math.isfinite(x) for x in v)
                or not 0 < math.sqrt(sum(x*x for x in v)) <= 1.0):
                raise ValueError("Invalid translation intent")
        else:
            raise ValueError("Unsupported intent")


def _hash(path):
    return sha256(path.read_bytes()).hexdigest()


def _native(path, expected_sha, error):
    if (not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= MAX_BYTES
        or not isinstance(expected_sha, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_sha)):
        raise error("Invalid sealed IFC path, digest or byte limit")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected_sha or not raw.lstrip().startswith(b"ISO-10303-21;"):
        raise error("IFC digest or STEP signature mismatch")
    try:
        f = ifcopenshell.open(str(path))
        if f.schema_identifier != "IFC4" or len(f.by_type("IfcProject")) != 1:
            raise error("Exact IFC4 and one project required")
        if not 0 < len(list(f)) <= MAX_ENTITIES:
            raise error("Native entity limit")
        gids = [e.GlobalId for e in f.by_type("IfcRoot")]
        if (any(not isinstance(x, str) or not re.fullmatch(r"[0-9A-Za-z_$]{22}", x) for x in gids)
            or len(set(gids)) != len(gids)):
            raise error("Invalid/duplicate native identity")
        scale = float(ifcopenshell.util.unit.calculate_unit_scale(f))
        if scale not in (1., .001):
            raise error("Unsupported native unit")
        logger = ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(f, logger, express_rules=False)
        if logger.statements:
            raise error("Native schema findings")
    except (RuntimeError, TypeError, AttributeError) as exc:
        raise error("Invalid native IFC") from exc
    return f, scale


def _typed(value, refs, path):
    if isinstance(value, ifcopenshell.entity_instance):
        if value.id():
            refs.append((path, value.id()))
            return ("ref",)
        return ("inline", value.is_a(), tuple(_typed(x, refs, path + (i,)) for i, x in enumerate(value)))
    if value is None:
        return ("null",)
    if type(value) is bool:
        return ("bool", value)
    if type(value) is int:
        return ("int", value)
    if type(value) is float:
        if not math.isfinite(value):
            raise CandidateRejected("Nonfinite native real")
        return ("real", round(value, 9))
    if type(value) is str:
        return ("str", value)
    if type(value) in (tuple, list):
        return ("aggregate", tuple(_typed(x, refs, path + (i,)) for i, x in enumerate(value)))
    raise MatchingUnresolved("Unknown IFC primitive")


def _graph(model):
    labels, outgoing, incoming = {}, {}, defaultdict(list)
    for e in model:
        refs = []
        labels[e.id()] = (e.is_a(), tuple(
            (e.attribute_name(i), _typed(v, refs, (i,))) for i, v in enumerate(e)))
        outgoing[e.id()] = tuple(refs)
        for path, target in refs:
            incoming[target].append((path, e.id()))
    if any(t not in labels for refs in outgoing.values() for _, t in refs):
        raise CandidateRejected("Dangling native graph")
    return labels, outgoing, incoming


def _colors(values_a, values_b):
    palette = {}
    def assign(values):
        return {i: palette.setdefault(v, len(palette)) for i, v in values.items()}
    return assign(values_a), assign(values_b)


def equivalent_graph(a, b):
    """Exact bounded labeled-graph match, not a hash-only equivalence claim.

    All typed attribute paths and graph edges must match under a bijection.
    Aggregate ordering is preserved, even for EXPRESS SET; native re-encoding
    can therefore be rejected. Search exhaustion is unresolved, not success.
    """
    la, oa, ia = _graph(a)
    lb, ob, ib = _graph(b)
    if len(la) != len(lb):
        return False
    ca, cb = _colors(la, lb)
    for _ in range(len(la) + 1):
        if Counter(ca.values()) != Counter(cb.values()):
            return False
        def refine(colors, out, inc):
            return {i: (c, tuple((p, colors[t]) for p, t in out[i]),
                        tuple(sorted((p, colors[t]) for p, t in inc[i])))
                    for i, c in colors.items()}
        na, nb = _colors(refine(ca, oa, ia), refine(cb, ob, ib))
        old = len(set(ca.values()) | set(cb.values()))
        ca, cb = na, nb
        if len(set(ca.values()) | set(cb.values())) == old:
            break
    if Counter(ca.values()) != Counter(cb.values()):
        return False
    groups = defaultdict(list)
    for j, c in cb.items():
        groups[c].append(j)
    mapping, used = {}, set()
    # Candidate ordering is deterministic and independent of IFC authoring arm.
    order = sorted(la, key=lambda i: (len(groups[ca[i]]), -len(oa[i])-len(ia[i]), i))
    outgoing_b = {j: dict(edges) for j, edges in ob.items()}
    visits = 0

    def compatible(i, j):
        for p, t in oa[i]:
            dest = outgoing_b[j].get(p)
            if dest is None or (t == i and dest != j) or (t in mapping and mapping[t] != dest):
                return False
        for p, other in ia[i]:
            if other in mapping and outgoing_b[mapping[other]].get(p) != j:
                return False
        return True

    def search(index):
        nonlocal visits
        if index == len(order):
            return True
        i = order[index]
        for j in groups[ca[i]]:
            if j in used:
                continue
            visits += 1
            if visits > MAX_SEARCH:
                raise MatchingUnresolved("Graph correspondence search limit")
            if not compatible(i, j):
                continue
            mapping[i] = j
            used.add(j)
            if search(index + 1):
                return True
            used.remove(j)
            del mapping[i]
        return False
    return search(0)


def _bounds(e):
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    shape = ifcopenshell.geom.create_shape(settings, e)
    xyz = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
    if not len(xyz) or not np.isfinite(xyz).all():
        raise MatchingUnresolved("Missing native geometry")
    return np.stack((xyz.min(axis=0), xyz.max(axis=0)))


def _expected(source, scale, intent):
    """Native-only oracle from private intent; no compiler replay."""
    try:
        target = source.by_guid(intent.target_guid)
    except RuntimeError as exc:
        raise SourceBlocked("Private target not in source") from exc
    if intent.operation == "wall_name":
        if not target.is_a("IfcWall") or target.Name == intent.new_name:
            raise SourceBlocked("Not a nontrivial wall rename")
        target.Name = intent.new_name
        return (target.GlobalId,)
    if not target.is_a("IfcOpeningElement") or len(target.HasFillings) != 1 or len(target.VoidsElements) != 1:
        raise SourceBlocked("Unsupported native host topology")
    window = target.HasFillings[0].RelatedBuildingElement
    wall = target.VoidsElements[0].RelatingBuildingElement
    op, wp, hp = target.ObjectPlacement, window.ObjectPlacement, wall.ObjectPlacement
    if (not window.is_a("IfcWindow") or not wall.is_a("IfcWall")
        or any(p is None or not p.is_a("IfcLocalPlacement") for p in (op, wp, hp))
        or op.PlacementRelTo != hp or wp.PlacementRelTo != op
        or {x.id() for x in source.get_inverse(op)} != {target.id(), wp.id()}
        or {x.id() for x in source.get_inverse(wp)} != {window.id()}):
        raise SourceBlocked("Unsupported dependent placement")
    rel = op.RelativePlacement
    if not rel.is_a("IfcAxis2Placement3D") or len(source.get_inverse(rel)) != 1:
        raise SourceBlocked("Unsupported/shared relative placement")
    point = rel.Location
    if len(source.get_inverse(point)) != 1 or len(point.Coordinates) != 3:
        raise SourceBlocked("Unsupported/shared native placement point")
    parent = ifcopenshell.util.placement.get_local_placement(hp)
    direction = np.asarray(parent[:3, 0], dtype=float)
    idx = int(np.argmax(np.abs(direction)))
    axis = np.zeros(3)
    axis[idx] = np.sign(direction[idx])
    shift = np.asarray(intent.world_delta_m, dtype=float)
    if (idx not in (0, 1) or not np.allclose(direction, axis, atol=TOL, rtol=0)
        or not np.allclose(shift, axis * np.dot(shift, axis), atol=TOL, rtol=0)):
        raise SourceBlocked("Unsupported world translation")
    host_box = _bounds(wall)
    target_box = _bounds(target) + shift
    if target_box[0, idx] < host_box[0, idx]-TOL or target_box[1, idx] > host_box[1, idx]+TOL:
        raise SourceBlocked("Intent exits host range")
    for relation in wall.HasOpenings:
        other = relation.RelatedOpeningElement
        if other == target:
            continue
        box = _bounds(other)
        if target_box[0, idx] < box[1, idx]-TOL and target_box[1, idx] > box[0, idx]+TOL:
            raise SourceBlocked("Intent overlaps other opening")
    local = np.linalg.solve(parent[:3, :3], shift / scale)
    point.Coordinates = tuple(float(x) for x in np.asarray(point.Coordinates) + local)
    return (target.GlobalId, window.GlobalId, wall.GlobalId)


def grade(*, source_path, source_sha, candidate_path, candidate_sha, intent):
    """Return a bounded native strict decision; unknowns are never passes."""
    source_path, candidate_path = Path(source_path), Path(candidate_path)
    report = {"version": VERSION, "metric_origin": "surrogate",
              "official_equivalence": False, "strict_pass": False,
              "status": "UNRESOLVED", "source_sha256": source_sha,
              "candidate_sha256": candidate_sha}
    def finish(status, reason, **extra):
        return dict(report, status=status, reason=reason, strict_pass=status=="PASS", **extra)
    if source_path.resolve() == candidate_path.resolve():
        return finish("FAIL", "Aliased source/result")
    try:
        source, scale = _native(source_path, source_sha, SourceBlocked)
        affected = _expected(source, scale, intent)
        expected_boxes = {gid: _bounds(source.by_guid(gid)) for gid in affected}
    except (SourceBlocked, RuntimeError, MatchingUnresolved) as exc:
        return finish("BLOCKED_SOURCE", str(exc))
    try:
        candidate, result_scale = _native(candidate_path, candidate_sha, CandidateRejected)
        if result_scale != scale:
            return finish("FAIL", "Native length unit changed")
        if not equivalent_graph(source, candidate):
            return finish("FAIL", "Native graph differs from private intent or collateral state")
        for gid, box in expected_boxes.items():
            if not np.allclose(_bounds(candidate.by_guid(gid)), box, atol=TOL, rtol=0):
                return finish("FAIL", "Native world geometry differs from private intent")
        if _hash(source_path) != source_sha or _hash(candidate_path) != candidate_sha:
            return finish("UNRESOLVED", "Sealed artifact changed during grading")
        return finish("PASS", "Exact bounded intent and preservation checks passed",
                      native_graph_equal=True, geometry_checks=len(expected_boxes))
    except CandidateRejected as exc:
        return finish("FAIL", str(exc))
    except (MatchingUnresolved, RuntimeError) as exc:
        return finish("UNRESOLVED", str(exc))
