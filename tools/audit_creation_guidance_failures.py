"""Post-hoc read-only diagnostics of the frozen rejected OWN guidance submissions.
No repairs, compiler runs, Python execution, provider calls or score changes.
Only hashes, numeric spans, element kinds and non-sensitive findings published.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import ast,json,re,argparse
from lxml import etree
from tools import evaluate_creation_guidance_actual as ev
from tools import analyze_creation_guidance_actual as analysis
from src.runner.one_shot_text_transport import (
    need,digest,_lines,decode_envelope,apply_text_submission,
)
from src.imperative_control.tool_policy import ALLOWED_IMPORT_ROOTS
from src.direct_markup.document_edit_candidate import canonical_document

REPORT=ev.w.ROOT/"reports/g3_creation_guidance_failure_audit_20261201.json"

def tag(line):
    m=re.search(r"<(/?[\w:.-]+)",line)
    return m.group(1) if m else None

def record_id(line):
    m=re.search(r'\bid="([^"]+)"',line)
    return m.group(1) if m else None

def xml_findings(arm,base,raw,edits):
    lines=_lines(base)
    findings=[];spans=[]
    ids={record_id(l):j for j,l in enumerate(lines) if record_id(l) is not None}
    for h in edits:
        st,en=h["start"],h["end"];repl=h["text"].splitlines()
        kinds=[tag(l) for l in repl]
        evidence={"start":st,"end":en,"replacement_lines":len(repl),
                  "base_at_start":tag(lines[st]) if st<len(lines) else None,
                  "base_previous":tag(lines[st-1]) if st>0 else None,
                  "replacement_kinds":kinds}
        spans.append(evidence)
        # Existing single record replaced at a different original coordinate.
        if en==st+1 and len(repl)==1 and record_id(repl[0]) in ids:
            wanted=ids[record_id(repl[0])]
            if wanted!=st:
                findings.append({"kind":"EXISTING_RECORD_WRONG_SPAN","submitted_index":st,
                                 "existing_record_index":wanted,"record_kind":tag(repl[0]),
                                 "original_overwritten_kind":tag(lines[st])})
        if st==en and st>0 and st<len(lines):
            prev=tag(lines[st-1]);cur=tag(lines[st])
            if arm=="D_FULL" and prev=="/Resources" and cur=="/IfcGraph":
                findings.append({"kind":"INSERT_AFTER_SECTION_CLOSE","section":"Resources",
                                 "submitted_index":st,"section_close_index":st-1})
            if arm=="D_MANAGED" and prev=="/Elements" and cur=="Relations" and "Wall" in kinds:
                findings.append({"kind":"INSERT_AFTER_SECTION_CLOSE","section":"Elements",
                                 "submitted_index":st,"section_close_index":st-1})
        if en<len(lines) and kinds and kinds[-1] in ("/Objects","/Resources","/Elements") and tag(lines[en])==kinds[-1]:
            findings.append({"kind":"DUPLICATE_SECTION_CLOSE_AT_SPAN_BOUNDARY","section":kinds[-1][1:],"following_index":en})
        if arm=="D_MANAGED" and "Levels" in kinds:
            findings.append({"kind":"LEGACY_LEVELS_SECTION_AUTHORED",
                             "submitted_index":st,"allowed_by_legacy_reference":True,"allowed_by_editable_grammar":False})
    final=apply_text_submission(arm,base,raw)
    shape={"final_sha256":digest(final),"final_bytes":len(final),"spans":spans}
    try:
        root=etree.fromstring(final,parser=etree.XMLParser(resolve_entities=False,load_dtd=False,no_network=True,huge_tree=False,recover=False))
    except etree.XMLSyntaxError as e:
        shape["xml_parse_error"]={"line":e.position[0],"column":e.position[1],"type":e.error_log.last_error.type_name if e.error_log.last_error is not None else None}
        return findings,shape
    shape["root_child_kinds"]=dict(Counter(etree.QName(n).localname for n in root))
    counts=Counter(n.get("id") for n in root.iter() if n.get("id"))
    shape["duplicate_id_count"]=sum(v>1 for v in counts.values())
    if arm=="D_FULL":
        by_id={n.get("id"):n for n in root.iter() if n.get("id") and counts[n.get("id")]==1}
        def follow(n,*attrs):
            for attr in attrs:n=by_id[n.get(attr).lstrip("#")]
            return n
        for n in root.iter():
            if etree.QName(n).localname!="Wall" or n.get("id") in ids:continue
            try:
                p=follow(n,"ObjectPlacement","RelativePlacement","Location")
                if n.get("localOrigin") is not None and p.get("Coordinates") is not None:
                    findings.append({"kind":"NATIVE_LIFTED_LOCAL_ORIGIN_BOTH_DECLARED",
                                     "values_equal":json.loads(n.get("localOrigin"))==json.loads(p.get("Coordinates"))})
            except (KeyError,AttributeError,ValueError,TypeError):pass
    return findings,shape

def inspect_submission(arm,base,raw):
    try:
        obj=decode_envelope(raw)
    except Exception:
        try:
            obj=json.loads(raw)
        except json.JSONDecodeError as e:
            return [{"kind":"JSON_SYNTAX","parser_message":e.msg,"error_index":e.pos,"response_chars":len(raw.decode("utf8"))}],{}
        return [{"kind":"FILE_IDENTITY_COPY","filename_matches":obj.get("filename")==("solution.py" if arm=="I_NATIVE" else "building.xml"),
                 "supplied_hash_length":len(str(obj.get("base_sha256"))),"expected_hash_length":64,
                 "hash_matches":obj.get("base_sha256")==digest(base)}],{}
    if arm=="I_NATIVE":
        code=apply_text_submission(arm,base,raw)
        tree=ast.parse(code);imports=set()
        for n in ast.walk(tree):
            if isinstance(n,ast.Import):imports.update(x.name.split(".")[0] for x in n.names)
            if isinstance(n,ast.ImportFrom) and n.module:imports.add(n.module.split(".")[0])
        return [{"kind":"PYTHON_IMPORT_POLICY","disallowed_roots":sorted(imports-ALLOWED_IMPORT_ROOTS)}],{"candidate_sha256":digest(code),"executed":False}
    return xml_findings(arm,base,raw,obj["edits"])

def run():
    expected,evaluated=analysis.load()
    with TemporaryDirectory(prefix="own-guidance-failure-audit-") as t:
        i,c,subs=ev.read_actual(Path(t))
        need(c==expected,"Original collection drift")
        results={}
        for slot in i.order:
            raw,final=subs[slot]
            outcome=evaluated["results"][slot]["result"]
            if final is not None:continue
            need(outcome["itt_success"] is False and outcome["status"]=="SUBMISSION_REJECTED","Unexpected original outcome")
            arm=slot.split("/")[-1];base=i.bundles[slot].base(arm)
            need(digest(raw)==c["slots"][slot]["receipt"]["submission_sha256"],"Envelope hash mismatch")
            findings,detail=inspect_submission(arm,base,raw)
            need(findings,"No specific evidence; do not infer cause")
            results[slot]={"original_rejection":c["slots"][slot]["rejection_diagnostic"],
                "original_itt_success":False,"submission_sha256":digest(raw),"base_sha256":digest(base),
                "findings":findings,"detail":detail}
        # Conflicting legacy documentation is present in the real shared packet.
        for slot in i.order:
            packet=json.loads(i.requests[slot]["input"])
            note=packet["shared"]["source_text"]["language.md"]
            need("ordered sections (Levels, Elements, optional Relations)" in note and "root is Building" in note,
                 "Legacy reference evidence changed")
            base=i.bundles[slot].base("D_MANAGED")
            root=etree.fromstring(base)
            need(etree.QName(root).localname=="ManagedState" and [etree.QName(n).localname for n in root]==["Elements","Relations"],"Managed grammar changed")
        counts=Counter(f["kind"] for r in results.values() for f in r["findings"])
        affected={k:sum(any(f["kind"]==k for f in r["findings"]) for r in results.values()) for k in counts}
        positional={"EXISTING_RECORD_WRONG_SPAN","INSERT_AFTER_SECTION_CLOSE","DUPLICATE_SECTION_CLOSE_AT_SPAN_BOUNDARY"}
        npos=sum(any(f["kind"] in positional for f in r["findings"]) for r in results.values())
        need(len(results)==16 and npos==10,"Unexpected failure inventory")
        return {"status":"POST_HOC_FAILURE_AUDIT_NO_SCORE_CHANGE","collection_sha256":analysis.COLLECTION_SHA,
                "evaluation_sha256":analysis.EVALUATION_SHA,"manifest_sha256":ev.w.PIN,
                "original_success":20,"original_failure":16,"original_unresolved":0,
                "rejected_slots_examined":len(results),"slots_with_position_evidence":npos,
                "affected_slots_by_kind":affected,"observations_by_kind":dict(counts),
                "documentation_conflict":{"all_36_requests":True,"legacy_reference":"Building / Levels, Elements, optional Relations",
                   "editable_managed_grammar":"ManagedState / Elements, Relations",
                   "clarification_explicitly_corrects_root_sections":False},
                "findings_overlap":True,"causal_attribution":"observed violations, not counterfactual model performance",
                "candidate_repair":False,"candidate_execution":False,"additional_provider_calls":0,
                "results":results}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--write-report",action="store_true")
    args=p.parse_args();r=run()
    if args.write_report:print("AUDIT_SHA256",ev.write(REPORT,r),flush=True)
    print(json.dumps({k:v for k,v in r.items() if k!="results"},sort_keys=True),flush=True)
if __name__=="__main__":main()
