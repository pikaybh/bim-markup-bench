"""Prospective paired guidance ablation; entirely offline.

Six fresh wall-only source families, each with all six arm/guidance cells.
Balanced Williams sequence: each cell once per position, each directed
adjacent pair once. No model responses, provider client or worker admission.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import argparse,json
from src.runner import creation_guidance_candidate as clarified
from src.runner import own_pilot_protocol_candidate as baseline
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import digest,need
from src.runner import own_crud_native_core as core
from src.runner import own_pilot_live_collection as price
from tools.own_crud_cohort_candidate import prepare

ROOT=own.ROOT
MANIFEST=ROOT/"configs/own_g3_creation_guidance_ablation_v1.json"
GUIDE_SHA="897651b58bc968b6be3e752d9e6a2e6a0235b2a6dfc984dd8726087e6b8efc9d"
CORE_SHA="a33c95eae894e4e8af17569fd053a7deaf8cb614c59c38bd5e9135d17e68d5a9"
CELLS=tuple(v+"/"+a for a in own.ARMS for v in ("baseline","clarified"))
# Fixed values specified before any calibration or generation. All walls
# remain straight positive-X, metre-unit, freestanding, level zero.
SCENES=(
 ("Gallery",(-8.,-2.,0.),4.25,2.75,.22, (1.,6.,0.),3.75,3.15,.24),
 ("Pavilion",(2.,-7.,0.),3.25,3.05,.18, (-6.,4.,0.),5.25,2.65,.16),
 ("Atrium",(-3.,-4.,0.),6.25,3.55,.30, (2.,7.,0.),2.75,3.45,.28),
 ("Archive",(4.,-6.,0.),2.5,2.25,.14, (-7.,3.,0.),4.5,2.35,.12),
 ("Concourse",(-9.,-5.,0.),5.5,3.25,.26, (0.,8.,0.),6.5,3.65,.32),
 ("Lounge",(1.,-8.,0.),3.75,2.55,.20, (-4.,5.,0.),3.25,2.85,.20),
)

def cases():
    out=[]
    for n,(name,base,l,h,t,origin,length,height,thick) in enumerate(SCENES,1):
        x,y,z=origin
        fmt=lambda v:format(v,"g")
        pos=lambda v:"("+", ".join(map(fmt,v))+")"
        out.append({"id":f"OWN-GUIDE-PAIR-{n:03d}","operation":"CREATE_WALL","label":name,
            "walls":[(name+" Boundary",base,l,h,t),(name+" Screen",(0.,0.,0.),2.,2.4,.15)],
            "create":{"origin":origin,"length":length,"height":height,"thickness":thick},
            "instruction":f"On Level 1 create exactly one freestanding straight wall from {pos(origin)} to {pos((x+length,y,z))} metres, {fmt(height)} m high and {fmt(thick)} m thick, with thickness extending in positive Y. Preserve all existing objects, identities, geometry and relationships except the necessary containment membership."})
    return tuple(out)

def orders():
    base=(0,1,5,2,4,3)
    seq=tuple(tuple(CELLS[(n+i)%6] for i in base) for n in range(6))
    need(all(Counter(row)==Counter(CELLS) for row in seq),"Wrong cell roster")
    need(all(Counter(r[j] for r in seq)==Counter(CELLS) for j in range(6)),"Position imbalance")
    pairs=Counter((a,b) for row in seq for a,b in zip(row,row[1:]))
    need(pairs==Counter((a,b) for a in CELLS for b in CELLS if a!=b),"Adjacency imbalance")
    return seq

def build_inputs(folder):
    need(digest(clarified.GUIDE.read_bytes())==GUIDE_SHA,"Guide changed")
    need(digest(Path(core.__file__).read_bytes())==CORE_SHA,"Oracle changed")
    reqs={};entries=[]
    for case,order in zip(cases(),orders(),strict=True):
        task=case["id"];path=folder/task;path.mkdir()
        source,b=prepare(case,path)
        row={"task_id":task,"source_family":case["label"],"source_sha256":b.source_sha,
             "source_bytes":source.stat().st_size,"case_spec":case,
             "case_spec_sha256":digest(json.dumps(case,sort_keys=True).encode()),"order":list(order),"cells":{}}
        for cell in order:
            variant,arm=cell.split("/")
            req=(baseline if variant=="baseline" else clarified).request(b,arm)
            reqs[task+"/"+cell]=req
            row["cells"][cell]={"request_sha256":digest(baseline.render(req).encode()),
              "count_request_sha256":digest(baseline.render(baseline.count_request(req)).encode()),
              "base_sha256":digest(b.base(arm)),"provider_input_count":None}
        entries.append(row)
    need(len(reqs)==36 and len({r["source_sha256"] for r in entries})==6,"Roster/source collision")
    return entries,reqs

def make_manifest(folder,tokenizer_python):
    entries,reqs=build_inputs(folder)
    counts=own.reference_counts(tokenizer_python,{k:r["instructions"]+"\n"+r["input"] for k,r in reqs.items()})
    for e in entries:
        for cell,row in e["cells"].items():
            n=counts["counts"][e["task_id"]+"/"+cell]
            row["local_reference_tokens"]={k:n[k] for k in counts["encoding_sha256"]}
            row["local_render_sha256"]=n["sha256"]
            need(all(0<v<=baseline.INPUT_CAP for v in row["local_reference_tokens"].values()),"Input limit")
    return {"status":"PROSPECTIVE_NOT_APPROVED_NOT_PREREGISTERED","protocol_id":"OWN-G3-GUIDANCE-ABLATION-V1",
      "model":baseline.MODEL,"guidance_sha256":GUIDE_SHA,"oracle_sha256":CORE_SHA,
      "design":"six tasks crossed with three representations and two guidance variants",
      "task_count":6,"slots":36,"order_design":"six-cell Williams balanced positions and directed adjacent pairs",
      "cases":entries,"input_cap":baseline.INPUT_CAP,"output_cap":baseline.OUTPUT_CAP,
      "attempts_per_slot":1,"retries":0,"feedback_rounds":0,"concurrency":1,
      "total_reserve_micro":36*price.CACHE_RESERVE_MICRO,"proposed_token_budget_usd":"0.30",
      "cache_policy":price.CACHE_POLICY,"provider_calls":0,"approved_spend_usd":"0",
      "live_launch_allowed":False,"actual_python_admission_implemented":False,
      "official_tasks_scored":0,"historical_plan_changed":False,
      "primary_outcome":"independent native PASS in all scheduled slots; failures retained, unresolved environment blocks reported separately",
      "secondary_outcomes":["paired guidance differences within arm and task","input/output/total tokens across all attempts","known submission and compiler rejection categories","cost estimates including cache and count contingency"],
      "analysis_unit":"task-paired, six tasks per arm, exploratory only",
      "reference_tokenizer":{k:v for k,v in counts.items() if k!="counts"}}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--tokenizer-python",required=True);ap.add_argument("--write",action="store_true")
    a=ap.parse_args()
    with TemporaryDirectory() as t: m=make_manifest(Path(t),a.tokenizer_python)
    raw=(json.dumps(m,sort_keys=True,indent=2)+"\n").encode()
    if a.write:
        with MANIFEST.open("xb") as f:f.write(raw)
    else:need(MANIFEST.read_bytes()==raw,"Ablation manifest drift")
    print("MANIFEST_SHA256",digest(raw),flush=True)
    for k in m["reference_tokenizer"]["encoding_sha256"]:
        n=[r["local_reference_tokens"][k] for e in m["cases"] for r in e["cells"].values()]
        print(k,min(n),max(n),flush=True)
    print("SLOTS",m["slots"],"RESERVE",m["total_reserve_micro"],flush=True)
if __name__=="__main__":main()
