"""Bounded acquisition of the preselected nine public artificial task pairs.
No model/provider calls, no answer parsing, no engine changes. Separate source
and grader-only reference storage; publisher card is not per-asset clearance.
"""
import hashlib,json,os,re,urllib.request
from pathlib import Path
from collections import Counter
from tools import select_external_unseen_candidate as s
REV="0ae510bd21865def4e2c6145c1244f01a1e3bcb9"
PIN="2516586656714b572b4f6765907df9cea17028ccc10b234aa7c040e20735f3ac"
README_SHA="8f0c7e5b67cd5f155f6570a713fd5f75ed8202614734e37df3566efa045460d2"
REPORT=s.ROOT/"reports/external_bim_edit_unseen_acquisition_v1_20261202.json"
def root():
    p=Path(os.environ["LOCALAPPDATA"])/"bim-markup-bench-external-unseen-v1"
    s.need(p.is_absolute() and not p.is_symlink() and not p.resolve().is_relative_to(s.ROOT.resolve()),"Unsafe storage")
    return p
def git_oid(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
def get(path,size):
    s.need(re.fullmatch(r"README\.md|simple/[a-zA-Z0-9_-]+\.ifc",path) is not None,"Unexpected path")
    url="https://huggingface.co/datasets/BIM-Edit/BIM-Edit/resolve/"+REV+"/"+path
    req=urllib.request.Request(url,headers={"User-Agent":"bim-markup-bench-public-asset-verifier/1.0"})
    with urllib.request.urlopen(req,timeout=25) as f:
        from urllib.parse import urlparse
        u=urlparse(f.geturl())
        s.need(u.scheme=="https" and (u.hostname=="huggingface.co" or u.hostname.endswith(".huggingface.co") or u.hostname.endswith(".hf.co")),"Unexpected publisher redirect")
        raw=f.read(size+1)
    s.need(len(raw)<=size,"Asset exceeds fixed read limit")
    return raw
def verified(raw,meta):
    s.need(len(raw)==meta["size"] and not meta.get("lfs") and git_oid(raw)==meta["oid"],"Publisher bytes mismatch")
    return s.sha(raw)
def write_once(p,raw):
    if p.exists():
        s.need(p.is_file() and not p.is_symlink() and p.read_bytes()==raw,"Stored artifact drift")
        return
    with p.open("xb") as h:h.write(raw);h.flush();os.fsync(h.fileno())
def metadata():
    q=json.loads(s.load_pin(s.REPORT,PIN))
    s.need(s.build(set(q["cached_path_hashes"]))==q,"Selection replay drift")
    t=json.loads(s.load_pin(s.ROOT/"data/bim_edit_remote_tree.json",s.TREE_SHA))
    files={x["path"]:x for x in t if x.get("type")=="file"}
    tasks={x["task_id"]:x for x in map(json.loads,s.load_pin(s.ROOT/"data/tasks.jsonl",s.TASK_SHA).splitlines())}
    rows=[]
    for i,t in enumerate(q["selected"]):
        r=tasks[t["task_id"]];a=s.path_of(r["input_ifc"]);b=s.path_of(r["ground_truth_ifc"])
        s.need(a==t["source_path"] and t["scene"]=="scene:A" and files[a]["size"]==t["source_metadata_bytes"],"Selected metadata drift")
        rot=(i//3+i%3)%3
        rows.append((t,a,b,list(s.ARMS[rot:]+s.ARMS[:rot])))
    s.need(len({p for _,a,b,_ in rows for p in (a,b)})==18 and sum(files[p]["size"] for _,a,b,_ in rows for p in (a,b))==2073566,"Bounded scope drift")
    return q,files,rows
def run():
    s.need(not REPORT.exists(),"Existing acquisition report; use read-only verification")
    q,files,rows=metadata();base=root();base.mkdir(exist_ok=True)
    for sub in ("sources","sealed-references"):
        (base/sub).mkdir(exist_ok=True);s.need(not (base/sub).is_symlink(),"Unsafe subdirectory")
    readme=get("README.md",65536)
    s.need(s.sha(readme)==README_SHA and re.search(rb"(?im)^license:\s*cc-by-4\.0\s*$",readme),"Pinned license card mismatch")
    write_once(base/"publisher_README.md",readme)
    out=[]
    for t,a,b,order in rows:
        tid=t["task_id"];r={"task_id":tid,"operation":t["operation"],"arm_order":order}
        for key,p,sub in (("source",a,"sources"),("reference",b,"sealed-references")):
            dest=base/sub/(tid+".ifc")
            raw=dest.read_bytes() if dest.is_file() and not dest.is_symlink() else get(p,files[p]["size"])
            h=verified(raw,files[p]);write_once(dest,raw)
            r[key]={"publisher_path":p,"size":len(raw),"git_blob_sha1":files[p]["oid"],"sha256":h}
        out.append(r);print("ACQUIRED",tid,r["source"]["size"],r["reference"]["size"],flush=True)
    # No semantic reference read; hash identity only.
    s.need(len({r[k]["sha256"] for r in out for k in ("source","reference")})==18,"Duplicate selected asset bytes")
    for op in s.OPS:
        for pos in range(3):s.need(Counter(r["arm_order"][pos] for r in out if r["operation"]==op)==Counter(s.ARMS),"Order confounding")
    report={"status":"PUBLISHER_BYTES_VERIFIED_NOT_LAUNCH_AUTHORIZED","selection_sha256":PIN,
        "model_revision":REV,"publisher_readme_sha256":README_SHA,"publisher_license":"CC BY 4.0",
        "per_asset_third_party_rights_certified":False,"provider_transfer_approved":False,
        "private_separate_source_reference_paths":True,"reference_semantics_read":False,
        "independent_lineage_verified":False,"provider_calls":0,"rows":out,
        "total_bytes":sum(r[k]["size"] for r in out for k in ("source","reference"))}
    with REPORT.open("xb") as f:f.write((json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
    print("ACQUISITION_SHA",s.sha(REPORT.read_bytes()),"BYTES",report["total_bytes"],flush=True)
if __name__=="__main__":run()
