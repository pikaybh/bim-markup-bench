"""Prospective metadata-only held-out candidate selection. No IFC or answer bytes.

Exclude all prior pilot task families and all locally cached asset families.
Path/alias components are conservative exposure proxies, not verified building
lineages. New trials remain blocked until independent lineage, rights, source
feasibility and separate authorization are confirmed.
"""
import argparse,hashlib,json,re
from pathlib import Path,PurePosixPath
from collections import Counter,defaultdict
ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"manifests/external_bim_edit_unseen_candidate_v1.json"
TASK_SHA="9bdf9536b94096a06e0e43bd4c59314d6427d3b939517576c7d4c13e1084ef83"
TREE_SHA="f1b150a576f3d72045819768215c34fd84602ab4f6a5f4d2f0202a0ae3a92a39"
PILOT_SHA="75b4847814dbefad95340556c0b62f9cda72cac319cd82ecb23ea4933c9ab694"
V2_SHA="71d371e14789f35991a929ba43645536b957fd50849bd23258c800c5a598029e"
FINAL_SHA="9f8a961e5f92e7ed089c680ee58e010b2aa16b040bba5830d6266e1dd0342976"
SEED="BIXML-external-unseen-v1-20261202-a71a192"
OPS=("create","delete","update")
ARMS=("D_MANAGED","I_NATIVE","D_FULL")
SOURCE_CAP=262144
TARGET_PER_OP=3
def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def load_pin(path,pin):
    raw=path.read_bytes();need(sha(raw)==pin,"Pinned metadata drift: "+path.name);return raw
def path_of(raw):
    need(isinstance(raw,str) and "\\" not in raw and "\x00" not in raw,"Invalid asset path")
    p=PurePosixPath(raw).parts
    need(len(p)==3 and p[0]=="data" and p[1] in ("artificial","realistic") and p[2].endswith(".ifc") and ".." not in p,"Invalid asset metadata")
    return ("simple/" if p[1]=="artificial" else "complex/")+p[2]
def family(path):
    # Both endpoints of every source/reference pair are also linked below.
    stem=path[:-4]
    for pattern in (r"(simple/task\d{3})-(?:create|delete|update)-.*",r"(simple/\d+)[_-](?:input|gt|ground-truth).*",r"(complex/[0-9a-f]{12})(?:-.*)?"):
        m=re.fullmatch(pattern,stem)
        if m:return m.group(1)
    return stem
def rank(s):return sha((SEED+"\n"+s).encode())
def select(rows,files,pilot_ids,cache_hashes):
    need(len({r["task_id"] for r in rows})==len(rows),"Duplicate task identity")
    need(pilot_ids<={r["task_id"] for r in rows},"Unknown historical task")
    parent={p:p for p in files}
    def find(x):
        while parent[x]!=x:
            parent[x]=parent[parent[x]];x=parent[x]
        return x
    def union(a,b):
        a,b=find(a),find(b)
        if a!=b:parent[max(a,b)]=min(a,b)
    labels={}
    for p in sorted(files):
        label=family(p)
        if label in labels:union(p,labels[label])
        else:labels[label]=p
    for r in rows:
        need(r["source"] in files and r["ref"] in files and r["source"]!=r["ref"] and r["operation"] in OPS,"Invalid task mapping")
        union(r["source"],r["ref"])
    groups=defaultdict(list)
    for p in sorted(files):groups[find(p)].append(p)
    component={p:sha(("\n".join(groups[find(p)])+"\n").encode()) for p in files}
    cache={p for p in files if sha(p.encode()) in cache_hashes}
    need(len(cache)==len(cache_hashes),"Unknown cached path hash")
    exposed={component[p] for p in cache}
    exposed|={component[r["source"]] for r in rows if r["task_id"] in pilot_ids}
    eligibility={};by_op=defaultdict(list)
    for r in sorted(rows,key=lambda x:x["task_id"]):
        s=r["source"];key=component[s]
        status=("HISTORICAL_PILOT" if r["task_id"] in pilot_ids else
            "EXPOSURE_COMPONENT" if key in exposed else
            "SOURCE_SIZE_EXCEEDS_COMMON_RESULT_CAP" if files[s]>SOURCE_CAP else "METADATA_CANDIDATE")
        eligibility[r["task_id"]]=status
        if status=="METADATA_CANDIDATE":by_op[r["operation"]].append(r)
    # Maximum-cardinality deterministic bipartite match: one task per exposure
    # proxy component; up to three tasks per operation. Never replace by scores.
    choices={}
    for op in OPS:
        best={}
        for r in sorted(by_op[op],key=lambda x:rank(x["task_id"])):
            best.setdefault(component[r["source"]],r)
        choices[op]=sorted(best.items(),key=lambda x:rank(x[1]["task_id"]))
    matched={}
    slots=[(op,k) for k in range(TARGET_PER_OP) for op in OPS]
    def assign(slot,seen):
        for group,r in choices[slot[0]]:
            if group in seen:continue
            seen.add(group)
            if group not in matched or assign(matched[group][0],seen):
                matched[group]=(slot,r);return True
        return False
    for slot in slots:assign(slot,set())
    selected=[r for _,r in sorted(matched.values(),key=lambda sr:(sr[0][1],OPS.index(sr[0][0])))]
    counts=Counter(r["operation"] for r in selected)
    planned=[]
    for n,r in enumerate(selected):
        planned.append({"task_id":r["task_id"],"operation":r["operation"],"category":r["category"],
            "scene":r["scene"],"source_path":r["source"],"source_metadata_bytes":files[r["source"]],
            "exposure_proxy_component_sha256":component[r["source"]],
            "arm_order":list(ARMS[n%3:]+ARMS[:n%3])})
    assets={p for r in selected for p in (r["source"],r["ref"])}
    return {"all_tasks":len(rows),"all_input_paths":len({r["source"] for r in rows}),"all_proxy_components":len(groups),
        "exposed_proxy_components":len(exposed),"cached_path_hashes":sorted(cache_hashes),"cached_path_count":len(cache),
        "historical_pilot_task_count":len(pilot_ids),"status_counts":dict(Counter(eligibility.values())),
        "metadata_candidate_by_operation":{op:len(by_op[op]) for op in OPS},
        "metadata_candidate_components_by_operation":{op:len(choices[op]) for op in OPS},
        "eligible_task_ids":sorted(k for k,v in eligibility.items() if v=="METADATA_CANDIDATE"),
        "selected":planned,"selected_by_operation":{op:counts[op] for op in OPS},
        "target_met":all(counts[op]==TARGET_PER_OP for op in OPS),
        "selected_distinct_proxy_components":len({component[r["source"]] for r in selected}),
        "planned_unique_asset_count_including_sealed_references":len(assets),
        "planned_asset_bytes_metadata_only":sum(files[p] for p in assets)}
def build(cache_hashes=None):
    raw=load_pin(ROOT/"data/tasks.jsonl",TASK_SHA)
    tree=json.loads(load_pin(ROOT/"data/bim_edit_remote_tree.json",TREE_SHA))
    pilot=json.loads(load_pin(ROOT/"manifests/pilot_36_candidate_v0.json",PILOT_SHA))
    v2=json.loads(load_pin(ROOT/"manifests/external_bim_edit_development_v2.json",V2_SHA))
    load_pin(ROOT/"reports/external_bim_edit_v2_actual_comparison.json",FINAL_SHA)
    need(all(sha((ROOT/p).read_bytes())==h for p,h in v2["engine_sha256"].items()),"Frozen engine drift")
    files={e["path"]:e["size"] for e in tree if e.get("type")=="file" and e["path"].endswith(".ifc")}
    need(all(type(v) is int and v>0 for v in files.values()),"Invalid file metadata")
    rows=[]
    for line in raw.splitlines():
        if not line.strip():continue
        r=json.loads(line)
        # Never use prompt, target, expected score, or reference bytes.
        rows.append({"task_id":r["task_id"],"operation":r["operation"],"category":r["category"],
             "scene":next(t for t in r["tags"] if t in ("scene:A","scene:R")),
             "source":path_of(r["input_ifc"]),"ref":path_of(r["ground_truth_ifc"])})
    need(len(rows)==324 and len({r["source"] for r in rows})==88,"Corpus drift")
    pids={r["task_id"] for r in pilot["tasks"]};need(len(pids)==36,"Pilot drift")
    if cache_hashes is None:
        cache_hashes={sha(p.relative_to(ROOT/"data/ifc").as_posix().encode()) for p in (ROOT/"data/ifc").rglob("*.ifc") if p.is_file()}
    q=select(rows,files,pids,cache_hashes)
    return {"status":"METADATA_ONLY_PROSPECTIVE_CANDIDATE_NOT_BLIND_CERTIFIED","seed":SEED,
        "selection_policy":"maximum cardinality, deterministic ranked matching, one task per exposure-proxy component, up to three per CRUD operation",
        "tasks_sha256":TASK_SHA,"tree_sha256":TREE_SHA,"pilot_sha256":PILOT_SHA,"v2_manifest_sha256":V2_SHA,
        "v2_comparison_sha256":FINAL_SHA,"engine_sha256":v2["engine_sha256"],
        "source_metadata_byte_cap":SOURCE_CAP,"target_per_operation":TARGET_PER_OP,
        **q,"independent_building_lineage_verified":False,"cross_benchmark_exposure_checked":False,
        "asset_rights_and_provider_transfer_approved":False,"source_bytes_verified":False,"reference_bytes_read":False,
        "ifc_bytes_read":False,"provider_calls":0,"approved_spend_usd":"0","launch_allowed":False}
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--check",action="store_true");a=ap.parse_args()
    if a.check:
        old=json.loads(REPORT.read_bytes());q=build(set(old["cached_path_hashes"]));need(q==old,"Candidate replay drift")
    else:
        need(not REPORT.exists(),"Existing selection; no overwrite")
        q=build()
        with REPORT.open("xb") as f:f.write((json.dumps(q,sort_keys=True,indent=2)+"\n").encode())
    print("MANIFEST_SHA256",sha(REPORT.read_bytes()),flush=True)
    print("SUMMARY",json.dumps({k:v for k,v in q.items() if k not in ("engine_sha256","cached_path_hashes","eligible_task_ids")},sort_keys=True),flush=True)
