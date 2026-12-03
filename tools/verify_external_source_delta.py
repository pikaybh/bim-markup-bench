"""External source-only controls for prospective source-defect delta v1.
No task prompt, target, model output, scorer or provider call."""
import json,hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import ifcopenshell
from lxml import etree
from src.runtime import standalone_object_graph as o,standalone_ifc_graph as g
from src.runtime import external_source_delta as x
from src.runtime.ifc_snapshot import snapshot_source
ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/"reports/external_bim_edit_11_source_roundtrip_20261201.json"
SCREEN=ROOT/"reports/external_bim_edit_36_source_screen_20261201.json"
REPORT=ROOT/"reports/external_source_delta_v1_controls_20261201.json"
def digest(b):return hashlib.sha256(b).hexdigest()
def run():
    assert digest(OLD.read_bytes())=="43bcb5560ec9ba6c61d1d800d7cf0e0e52c875c19a9dcaf6099efd7767204d68"
    assert digest(SCREEN.read_bytes())=="25b082663a227ecb8db683065ddb989e9766a2407643bf0e5e4222b0386f8bfc"
    old=json.loads(OLD.read_bytes());screen=json.loads(SCREEN.read_bytes())
    sources={r["source_sha256"]:ROOT/"data/ifc"/r["input_path"] for r in screen["rows"] if r.get("source_sha256") in old["sources"]}
    assert set(sources)==set(old["sources"]) and len(sources)==9
    rows={}
    with TemporaryDirectory(prefix="external-delta-controls-") as t:
        root=Path(t)
        for n,(sha,source) in enumerate(sorted(sources.items())):
            assert digest(source.read_bytes())==sha
            raw=o.export_object_source(source);native=ifcopenshell.open(str(source))
            row={"schema":native.schema_identifier,"source_findings":old["sources"][sha]["native_source_finding_count"]}
            dest=root/(str(n)+"-noop.ifc")
            try:
                report=x.compile_external_object_graph(raw,dest,trusted_source=source,source_sha256=sha)
                assert g.export_source(dest)==g.export_source(source)
                assert report["source_schema_findings"]==report["candidate_schema_findings"]==row["source_findings"]
                row["noop"]={**report,"status":"PASS"}
            except (ValueError,RuntimeError,OSError) as e:
                row["noop"]={"status":"REJECTED","reason":str(e)}
            print("NOOP",sha[:12],json.dumps(row["noop"],sort_keys=True),flush=True)
            # Metadata-only positive control unrelated to held-out task answers.
            # Add an independent valid IFC point; every existing record unchanged.
            obj=etree.fromstring(raw);idx=max(int(e.get("id")) for sec in obj for e in sec)+1
            etree.SubElement(obj[1],g.Q+"IfcCartesianPoint",id=str(idx),Coordinates="[1.2345678901234567,2.0,3.0]")
            edited=etree.tostring(obj,encoding="utf8",xml_declaration=True)
            dest=root/(str(n)+"-add.ifc")
            try:
                report=x.compile_external_object_graph(edited,dest,trusted_source=source,source_sha256=sha)
                actual=ifcopenshell.open(str(dest))
                assert x.records(native)=={k:v for k,v in x.records(actual).items() if k!=idx}
                assert actual.by_id(idx).Coordinates==(1.2345678901234567,2.0,3.0)
                row["independent_point_add"]={**report,"status":"PASS"}
            except (ValueError,RuntimeError,OSError) as e:row["independent_point_add"]={"status":"REJECTED","reason":str(e)}
            print("ADD",sha[:12],json.dumps(row["independent_point_add"],sort_keys=True),flush=True)
            assert digest(source.read_bytes())==sha
            rows[sha]=row
    return {"status":"PROSPECTIVE_SOURCE_ONLY_CONTROLS","policy":x.POLICY,"sources":rows,"source_count":9,
        "noop_pass":sum(v["noop"]["status"]=="PASS" for v in rows.values()),
        "point_add_pass":sum(v["independent_point_add"]["status"]=="PASS" for v in rows.values()),
        "provider_calls":0,"historical_scores_changed":False,"target_data_read":False}
if __name__=="__main__":
    r=run()
    with REPORT.open("xb") as f:f.write((json.dumps(r,sort_keys=True,indent=2)+"\n").encode())
    print("REPORT",digest(REPORT.read_bytes()),r["noop_pass"],r["point_add_pass"],flush=True)
