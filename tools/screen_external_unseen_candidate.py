"""Source-only feasibility and exposure audit, no provider, no new GT semantics."""
import json,os,re
from pathlib import Path
from collections import Counter
from tools import acquire_external_unseen_candidate as ac
from tools import select_external_unseen_candidate as sel
from tools import external_bim_edit_v2_candidate as v
from tools import screen_external_bim_edit_36 as screen
from src.runner.compact_source_access_candidate import CompactSourceBundle
from src.runner.matched_source_access_candidate import render,_source_lines
from src.runner.own_common_runner import reference_counts
from src.runner.own_pilot_protocol_candidate import count_request
import ifcopenshell
ACQ_SHA="f0a67cf29e9246e9cf8864f12d1adec5397ea894bae66861618639bd67e79fce"
REPORT=sel.ROOT/"reports/external_bim_edit_unseen_source_screen_v1_20261202.json"
# STEP root GUIDs appear as the first attribute; no names or GUIDs in report.
GUID=re.compile(rb"(?im)^\s*#\d+\s*=\s*IFC[A-Z0-9_]+\s*\(\s*'([0-3][0-9A-Za-z_$]{21})'")
def scan_exposure(acq):
    base=ac.root();new={}
    for r in acq["rows"]:
        p=base/"sources"/(r["task_id"]+".ifc");raw=p.read_bytes()
        sel.need(sel.sha(raw)==r["source"]["sha256"],"Source drift")
        m=ifcopenshell.open(str(p))
        products={e.GlobalId.encode() for e in m.by_type("IfcElement") if e.GlobalId}
        spatial={e.GlobalId.encode() for e in m.by_type("IfcSpatialElement") if e.GlobalId}
        new[r["task_id"]]={"products":products,"spatial":spatial,"source_sha":sel.sha(raw),"ref_sha":r["reference"]["sha256"]}
    roots=[sel.ROOT/"data",sel.ROOT/"tests"]
    roots+=sorted(p for p in base.parent.glob("bim-markup-bench-*") if p.is_dir() and p!=base)
    seen=set();sha_seen=set();old=[];skipped=0;total=0
    for root in roots:
        for p in sorted(root.rglob("*.ifc")):
            if not p.is_file() or p.is_symlink() or p.resolve() in seen:continue
            seen.add(p.resolve())
            size=p.stat().st_size
            if size>32*1024*1024 or total+size>256*1024*1024:
                skipped+=1;continue
            raw=p.read_bytes();total+=len(raw);h=sel.sha(raw)
            if h in sha_seen:continue
            sha_seen.add(h);old.append((h,set(GUID.findall(raw))))
    rows={}
    for tid,r in new.items():
        prod=r["products"];spatial=r["spatial"]
        peer=[(other,len(prod & b["products"]),len(spatial & b["spatial"])) for other,b in new.items() if tid!=other and (prod & b["products"] or spatial & b["spatial"])]
        rows[tid]={"source_exact_duplicate_in_prior_cache":r["source_sha"] in sha_seen,
            "reference_exact_duplicate_in_prior_cache":r["ref_sha"] in sha_seen,
            "source_element_guid_count":len(prod),"source_spatial_guid_count":len(spatial),
            "max_prior_shared_element_guids":max((len(prod&g) for _,g in old),default=0),
            "max_prior_shared_spatial_guids":max((len(spatial&g) for _,g in old),default=0),
            "new_source_guid_overlaps": [{"other_task_id":t,"element_guids":a,"spatial_guids":b} for t,a,b in peer]}
    return {"prior_cached_ifc_paths_scanned":len(seen)-skipped,"distinct_prior_byte_hashes":len(old),
        "prior_bytes_scanned":total,"prior_ifc_paths_skipped":skipped,"rows":rows,
        "scope":"repository data/tests and named local benchmark directories; not complete historical or publisher lineage proof"}
def make(source,row):
    sha=sel.sha(source.read_bytes())
    public={"task_id":row["task_id"],"instruction":row["prompt"],"input_file":"input.ifc"}
    bundle=CompactSourceBundle(source,public,source_sha=sha)
    views,ids,hashes=v.c.s.mask_observation(source,bundle)
    reqs,_=screen.make_requests(bundle,views,hashes)
    common=None
    entries={}
    for arm,req in reqs.items():
        payload=json.loads(req["input"]);shared=payload["shared"]
        shared["source_text"]["python.md"]=v.api.REFERENCE.read_text(encoding="utf8")
        shared["source_text"]["external_declarative.md"]=v.GUIDE.read_text(encoding="utf8")
        shared["source_catalog"]=[{"filename":n,"sha256":sel.sha(t.encode()),"utf8_bytes":len(t.encode()),
            "line_count":len(_source_lines(t.encode()))} for n,t in shared["source_text"].items()]
        shared["guidance"]+=" Read external_declarative.md and the updated python.md. The designated arm and literal submission syntax remain unchanged."
        h=sel.sha(render(shared).encode());sel.need(common is None or h==common,"Shared observation drift");common=h
        req["input"]=render(payload)
        entries[arm]={"source_sha256":sha,"base_sha256":sel.sha(bundle.base(arm)),"shared_sha256":h,
            "request_sha256":sel.sha(render(req).encode()),"count_request_sha256":sel.sha(render(count_request(req)).encode())}
    return reqs,entries,common,len(ids)
def run(tokenizer):
    sel.need(not REPORT.exists(),"Existing screen report")
    acq=json.loads(sel.load_pin(ac.REPORT,ACQ_SHA))
    q,_,planned=ac.metadata()
    v.stable_env()
    dev=json.loads(sel.load_pin(v.MANIFEST,sel.V2_SHA))
    sel.need(sel.sha(v.GUIDE.read_bytes())==dev["reference_sha256"]["external_declarative.md"] and sel.sha(v.api.REFERENCE.read_bytes())==v.PYTHON_SHA,"Guide drift")
    exposure=scan_exposure(acq)
    print("EXPOSURE",json.dumps(exposure,sort_keys=True),flush=True)
    tasks={r["task_id"]:r for r in map(json.loads,sel.load_pin(sel.ROOT/"data/tasks.jsonl",sel.TASK_SHA).splitlines())}
    results=[]
    for t in acq["rows"]:
        tid=t["task_id"];src=ac.root()/"sources"/(tid+".ifc")
        r={"task_id":tid,"operation":t["operation"],"arm_order":t["arm_order"],"source_sha256":t["source"]["sha256"]}
        stage="SOURCE_PROJECTION_MASK"
        try:
            sel.need(sel.sha(src.read_bytes())==r["source_sha256"],"Source drift")
            requests,entries,shared,n=make(src,tasks[tid])
            stage="LOCAL_TOKENIZER"
            counts=reference_counts(tokenizer,{a:req["instructions"]+"\n"+req["input"] for a,req in requests.items()})
            for a,e in entries.items():e["local_tokens"]={k:counts["counts"][a][k] for k in counts["encoding_sha256"]}
            peak=max(x for e in entries.values() for x in e["local_tokens"].values())
            r.update(arms=entries,shared_sha256=shared,masked_entity_count=n,max_reference_tokens=peak,
                status="OFFLINE_REQUEST_READY" if peak<=screen.INPUT_CAP else "REFERENCE_INPUT_CAP_EXCEEDED")
        except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError,RecursionError) as ex:
            r.update(status=stage+"_BLOCKED",error_type=type(ex).__name__)
        results.append(r);print("SCREEN",tid,r["status"],r.get("max_reference_tokens"),flush=True)
    ready=[r for r in results if r["status"]=="OFFLINE_REQUEST_READY"]
    report={"status":"SOURCE_ONLY_SCREEN_NOT_EXECUTION_AUTHORIZED","selection_sha256":ac.PIN,"acquisition_sha256":ACQ_SHA,
        "v2_manifest_sha256":sel.V2_SHA,"engine_sha256":dev["engine_sha256"],"exposure":exposure,
        "task_count":9,"planned_slots":27,"ready_tasks":len(ready),"ready_slots":3*len(ready),
        "status_counts":dict(Counter(r["status"] for r in results)),
        "max_reference_tokens":max((r.get("max_reference_tokens",0) for r in results),default=0),
        "local_token_totals_ready":{enc:sum(e["local_tokens"][enc] for r in ready for e in r["arms"].values()) for enc in ("cl100k_base","o200k_base")},
        "hypothetical_reserve_micro_all_slots":27*screen.RESERVE_MICRO,
        "independent_lineage_verified":False,"per_asset_rights_certified":False,"provider_transfer_approved":False,
        "new_reference_semantics_read":False,"provider_calls":0,"approved_spend_usd":"0","launch_allowed":False,"rows":results}
    with REPORT.open("xb") as f:f.write((json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
    print("REPORT_SHA",sel.sha(REPORT.read_bytes()),"SUMMARY",json.dumps({k:v for k,v in report.items() if k not in ("engine_sha256","rows","exposure")},sort_keys=True),flush=True)
if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--tokenizer-python",required=True,type=Path);a=p.parse_args();run(a.tokenizer_python)
