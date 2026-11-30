"""Independent exact source-relative evaluator for ONE repository-owned task."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import ifcopenshell
import ifcopenshell.validate

OWN_SHA="10d57d3eeb6e50fb51493b03d7cb508d57eadeb76719afaeb71fa6658c3ecf58"


def typed(v):
    if isinstance(v,ifcopenshell.entity_instance):
        if v.id():return ("ref",v.id(),v.is_a())
        return ("typed",v.is_a(),tuple(typed(x) for x in v))
    if isinstance(v,tuple):return ("tuple",tuple(typed(x) for x in v))
    if isinstance(v,float):return ("float",v.hex())
    return (type(v).__name__,v)


def records(f):
    return {e.id():(e.is_a(),tuple((e.attribute_name(i),typed(v))
                                   for i,v in enumerate(e))) for e in f}


def evaluate(source,result):
    for p in (source,result):
        if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=256*1024:
            raise ValueError("Unsafe OWN evaluator input")
    if sha256(source.read_bytes()).hexdigest()!=OWN_SHA:
        raise ValueError("Wrong OWN source digest")
    a,b=(ifcopenshell.open(str(p)) for p in (source,result))
    if a.schema_identifier!=b.schema_identifier:
        raise ValueError("Schema changed")
    walls=a.by_type("IfcWall")
    if len(walls)!=1 or walls[0].Name!="North Wall":
        raise ValueError("Wrong OWN wall inventory")
    solids=[x for rep in walls[0].Representation.Representations
            for x in rep.Items if x.is_a("IfcExtrudedAreaSolid")]
    if len(solids)!=1 or solids[0].Depth!=3.0:
        raise ValueError("Wrong OWN source depth")
    solid=solids[0]
    expected=records(a)
    cls,attrs=expected[solid.id()]
    expected[solid.id()]=(cls,tuple((n,typed(3.3) if n=="Depth" else v)
                                  for n,v in attrs))
    if records(b)!=expected:
        raise ValueError("Native typed graph differs beyond exact expected depth")
    logger=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(b,logger,express_rules=False)
    if logger.statements:
        raise ValueError("Unexpected native schema finding")
    return {"status":"OWN_EXACT_WALL_HEIGHT_PASS","metric_origin":"surrogate",
            "expected_depth_m":3.3,"observed_depth_m":float(b.by_id(solid.id()).Depth),
            "all_other_native_typed_attributes_equal":True,
            "entity_count":len(expected),"schema_identifier":b.schema_identifier,
            "official_score":None}


def main():
    if len(sys.argv)!=3:return 2
    try:report=evaluate(Path(sys.argv[1]),Path(sys.argv[2]))
    except (ValueError,RuntimeError,OSError,IndexError):
        print(json.dumps({"status":"OWN_EVALUATION_REJECTED"}))
        return 2
    print(json.dumps(report,sort_keys=True))
    return 0


if __name__=="__main__":raise SystemExit(main())
