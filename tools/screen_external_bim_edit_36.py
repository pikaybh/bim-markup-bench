"""Source-only screening of every row in the unchanged 36-task external roster.
No provider traffic, no GT content, no paid calls. Not an evaluation.
"""
import argparse,json
from collections import Counter
from pathlib import Path
from tools import external_bim_edit_smoke as s
from src.runner.one_shot_text_transport import need,digest
from src.runner.matched_source_access_candidate import render,_source_lines
from src.runner.own_common_runner import reference_counts
from src.runner.own_pilot_protocol_candidate import count_request
from src.data.bim_edit import read_tasks,repo_asset_path
from src.runner.compact_source_access_candidate import CompactSourceBundle
from src.runner.matched_source_access_candidate import MAX_SOURCE_BYTES

REPORT=s.ROOT/"reports/external_bim_edit_36_source_screen_20261201.json"
ROSTER_SHA="75b4847814dbefad95340556c0b62f9cda72cac319cd82ecb23ea4933c9ab694"
TASKS_SHA="9bdf9536b94096a06e0e43bd4c59314d6427d3b939517576c7d4c13e1084ef83"
ACTUAL_SHA="bc260e70e9592b72dc2c5998e0234beea29af9c0768cbf423e38c670273bc6ac"
INPUT_CAP=260000
OUTPUT_CAP=6000
RESERVE_MICRO=61500
ARMS=s.ORDER

def make_requests(bundle,views,hashes):
    requests={}
    for arm in ARMS:
        r=s.f.request(bundle,arm,"current","exact")
        r["instructions"]=r["instructions"].replace("public OWN task","public BIM-Edit task")
        r["max_output_tokens"]=OUTPUT_CAP
        p=json.loads(r["input"]);shared=p["shared"]
        for name,raw in views.items():shared["source_text"][name]=raw.decode("utf8")
        shared["source_catalog"]=[{"filename":n,"sha256":digest(t.encode()),
             "utf8_bytes":len(t.encode()),"line_count":len(_source_lines(t.encode()))}
             for n,t in shared["source_text"].items()]
        shared["guidance"]=s.NOTICE
        if arm=="D_FULL":
            p["treatment"]["authoring"]+=(" The displayed full.xml is a metadata-masked view. "
                "Use the original base hash below and only unmasked literal anchors.")
            p["treatment"]["observed_view_sha256"]=hashes["full.xml"]
        r["input"]=render(p);requests[arm]=r
    shared=[json.loads(x["input"])["shared"] for x in requests.values()]
    need(all(x==shared[0] for x in shared),"Shared inputs differ")
    return requests,digest(render(shared[0]).encode())

def row_inputs(row):
    src=s.ROOT/"data/ifc"/repo_asset_path(row["input_ifc"])
    need(src.is_file() and not src.is_symlink(),"Missing original source")
    sha=digest(src.read_bytes())
    public={"task_id":row["task_id"],"instruction":row["prompt"],"input_file":"input.ifc"}
    b=CompactSourceBundle(src,public,source_sha=sha)
    views,ids,hashes=s.mask_observation(src,b)
    reqs,shared=make_requests(b,views,hashes)
    return b,ids,hashes,reqs,shared

def screen(tokenizer):
    taskfile=s.ROOT/"data/tasks.jsonl"
    need(digest(s.PLAN.read_bytes())==ROSTER_SHA and digest(taskfile.read_bytes())==TASKS_SHA,"Roster drift")
    need(digest((s.ROOT/"reports/external_bim_edit_smoke_actual_20261201.json").read_bytes())==ACTUAL_SHA,"Previous result drift")
    plan=json.loads(s.PLAN.read_bytes());rows={r["task_id"]:r for r in read_tasks(taskfile)}
    output=[]
    for p in plan["tasks"]:
        row=rows[p["task_id"]];tid=row["task_id"]
        src=s.ROOT/"data/ifc"/repo_asset_path(row["input_ifc"])
        gt=s.ROOT/"data/ifc"/repo_asset_path(row["ground_truth_ifc"])
        result={"task_id":tid,"operation":row["operation"],"input_path":src.relative_to(s.ROOT/"data/ifc").as_posix(),"source_bytes":src.stat().st_size if src.is_file() else None,"reference_file_present":gt.is_file()}
        if tid==s.TASK: result["status"]="ALREADY_EVALUATED_NO_REPLAY"
        elif not src.is_file() or not gt.is_file():result["status"]="MISSING_ORIGINAL_OR_REFERENCE"
        elif src.stat().st_size>MAX_SOURCE_BYTES:result["status"]="SOURCE_BYTE_CAP_EXCEEDED"
        else:
            stage="SOURCE_PROJECTION_AND_MASK"
            try:
                b,ids,hashes,reqs,shared=row_inputs(row)
                result.update(source_sha256=b.source_sha,masked_entity_count=len(ids),
                    protected_ids=list(ids),observation_sha256=hashes,shared_sha256=shared)
                stage="LOCAL_TOKENIZER"
                counts=reference_counts(tokenizer,{a:r["instructions"]+"\n"+r["input"] for a,r in reqs.items()})
                result["arms"]={a:{"request_sha256":digest(render(r).encode()),"count_request_sha256":digest(render(count_request(r)).encode()),"base_sha256":digest(b.base(a)),
                     "local_tokens":{k:counts["counts"][a][k] for k in counts["encoding_sha256"]}}
                     for a,r in reqs.items()}
                peak=max(v for x in result["arms"].values() for v in x["local_tokens"].values())
                result["max_reference_tokens"]=peak
                result["status"]="LOCAL_REQUEST_READY_RIGHTS_AND_APPROVAL_PENDING" if peak<=INPUT_CAP else "REFERENCE_INPUT_CAP_EXCEEDED"
            except (ValueError,RuntimeError,TypeError,KeyError,AttributeError,OSError) as e:
                result.update(status=stage+"_BLOCKED",error_type=type(e).__name__)
        output.append(result)
        print("SCREEN",tid,result["status"],result.get("max_reference_tokens"),flush=True)
    eligible=[r for r in output if r["status"]=="LOCAL_REQUEST_READY_RIGHTS_AND_APPROVAL_PENDING"]
    n=3*len(eligible)
    return {"status":"SOURCE_ONLY_SCREEN_NOT_EXECUTION_AUTHORIZED","roster_sha256":ROSTER_SHA,"tasks_sha256":TASKS_SHA,"previous_actual_sha256":ACTUAL_SHA,
            "task_count":len(output),"counts":dict(Counter(r["status"] for r in output)),
            "eligible_operation_counts":dict(Counter(r["operation"] for r in eligible)),
            "eligible_exact_source_hashes":len({r["source_sha256"] for r in eligible}),
            "input_cap":INPUT_CAP,"output_cap":OUTPUT_CAP,"reserve_micro_per_slot":RESERVE_MICRO,
            "eligible_slots":n,"hypothetical_reserve_micro":n*RESERVE_MICRO,
            "provider_calls":0,"approved_spend_usd":"0","source_specific_rights_certified":False,
            "official_equivalence":False,"rows":output}

def main():
    p=argparse.ArgumentParser();p.add_argument("--tokenizer-python",required=True,type=Path);a=p.parse_args()
    need(not REPORT.exists(),"Existing screen report; no overwrite")
    report=screen(a.tokenizer_python)
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with REPORT.open("xb") as h:h.write(raw)
    print("REPORT_SHA256",digest(raw),flush=True)
    print("SUMMARY",json.dumps({k:v for k,v in report.items() if k!="rows"},sort_keys=True),flush=True)

if __name__=="__main__":main()
