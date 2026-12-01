"""Source-only baseline native validation for the 9 original IFC hashes.
No model submission, target data, or score modification."""
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import ifcopenshell,ifcopenshell.validate
from tools import external_bim_edit_cohort_live as c
from tools import diagnose_external_bim_edit_11 as d
from src.runtime import standalone_object_graph as g
from src.direct_markup.document_edit_candidate import canonical_document
from src.runner.one_shot_text_transport import digest,need
REPORT=c.s.ROOT/"reports/external_bim_edit_11_source_roundtrip_20261201.json"
DIAG_PIN="e9651725bdfc27193c5293a88001b7f3ed2b989f532c9c532dca7f5b05bd8bf8"
def summarize(model):
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log,express_rules=False)
    findings=[]
    for row in log.statements:
        ent=row.get("instance")
        kind=ent.is_a() if isinstance(ent,ifcopenshell.entity_instance) else None
        attr=row.get("attribute")
        # Keep only recognized schema identifiers (not raw values or geometry).
        import re
        attr=attr if isinstance(attr,str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*",attr) else None
        reason=row.get("message","")
        category="REQUIRED_NULL" if reason=="Attribute not optional" else "NATIVE_VALIDATOR_OTHER"
        findings.append((kind,attr,category))
    return [{"entity_class":k[0],"attribute":k[1],"category":k[2],"count":v} for k,v in sorted(Counter(findings).items(),key=lambda x:repr(x[0]))]
def main():
    d.verify_pins();need(digest(d.REPORT.read_bytes())==DIAG_PIN and not REPORT.exists(),"Diagnostic drift or duplicate")
    inputs=c.Inputs();sources={}
    for slot,(item,arm) in inputs.by_slot.items():
        sha=item.bundle.source_sha
        if sha in sources:continue
        need(digest(item.source.read_bytes())==sha,"Source drift")
        model=ifcopenshell.open(str(item.source))
        findings=summarize(model)
        base=item.bundle.base("D_FULL")
        record={"source_sha256":sha,"tasks":sorted({s.split("/")[0] for s,(x,a) in inputs.by_slot.items() if x.bundle.source_sha==sha}),
          "schema_identifier":model.schema_identifier,"native_source_validation_findings":findings,
          "native_source_finding_count":sum(x["count"] for x in findings)}
        with TemporaryDirectory(prefix="external-source-control-") as tmp:
            dest=Path(tmp)/"roundtrip.ifc"
            try:
                g.compile_object_graph(canonical_document("D_FULL",base),dest)
                out=ifcopenshell.open(str(dest))
                record.update(roundtrip_status="COMPILED",output_sha256=digest(dest.read_bytes()),
                              output_finding_count=sum(x["count"] for x in summarize(out)))
            except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError) as ex:
                known={"Native IFC schema validation rejected graph","Required attribute absent","Native state differs from requested XML","IFC reconstruction rejected invalid typed graph"}
                record.update(roundtrip_status="REJECTED",error_type=type(ex).__name__,reason=str(ex) if str(ex) in known else "Other rejection",message_sha256=digest(str(ex).encode()))
        need(digest(item.source.read_bytes())==sha,"Source drift")
        sources[sha]=record
        print("SOURCE_CONTROL",json.dumps(record,sort_keys=True),flush=True)
    need(len(sources)==9,"Source roster drift")
    d.verify_pins()
    report={"status":"SOURCE_ONLY_NATIVE_VALIDATION_AND_STRICT_ROUNDTRIP","diagnostic_sha256":DIAG_PIN,
      "source_count":len(sources),"source_native_validator_clean":sum(r["native_source_finding_count"]==0 for r in sources.values()),
      "roundtrip_compiled":sum(r["roundtrip_status"]=="COMPILED" for r in sources.values()),
      "provider_calls":0,"target_data_read":False,"first_attempt_scores_changed":False,"sources":sources}
    d.write(REPORT,report)
    print("SOURCE_REPORT_SHA256",digest(REPORT.read_bytes()),flush=True)
    print("SUMMARY",json.dumps({k:v for k,v in report.items() if k!="sources"}),flush=True)
if __name__=="__main__":main()
