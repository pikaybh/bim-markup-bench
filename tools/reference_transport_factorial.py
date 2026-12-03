"""Prospective 12-task, 144-slot representation x reference x transport design.
New deterministic synthetic sources, no dispatch, no authorization.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import argparse,json
from tools import reference_transport_candidate as f
from tools import creation_guidance_ablation as prev
from tools import analyze_creation_guidance_actual as historical
from src.runner.one_shot_text_transport import need,digest
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner import own_pilot_live_collection as price
from src.runner import own_crud_native_core as core

MANIFEST=f.ROOT/"configs/own_g3_reference_transport_factorial_v1.json"
# New source families and wall dimensions. Same simple create scope; no old
# outputs or private answer data in prompts. Frozen before model requests.
SCENES=(
 ("Courtyard",(-6.,-4.,0.),4.8,2.65,.19,(1.,4.,0.),3.6,2.8,.21),
 ("Terrace",(3.,-5.,0.),3.9,2.85,.16,(-5.,6.,0.),4.2,3.05,.23),
 ("Vestibule",(-4.,-6.,0.),5.1,3.2,.24,(2.,5.,0.),2.9,2.55,.17),
 ("Passage",(5.,-3.,0.),3.2,2.45,.13,(-6.,4.,0.),5.4,3.2,.26),
 ("Library",(-8.,-7.,0.),6.2,3.5,.29,(0.,6.,0.),4.6,3.4,.28),
 ("Meeting",(-3.,-8.,0.),2.8,2.6,.15,(3.,4.,0.),3.3,2.7,.18),
 ("Reception",(2.,-6.,0.),4.4,3.1,.21,(-4.,7.,0.),5.2,3.15,.22),
 ("Auditorium",(-7.,-2.,0.),5.7,3.6,.3,(1.,8.,0.),6.1,3.55,.31),
 ("WorkshopEast",(4.,-9.,0.),3.4,2.7,.2,(-3.,5.,0.),4.1,2.95,.2),
 ("ReadingRoom",(-5.,-3.,0.),4.6,2.9,.23,(2.,7.,0.),3.8,3.25,.25),
 ("WestHall",(1.,-7.,0.),6.4,3.3,.27,(-7.,5.,0.),5.6,3.45,.24),
 ("SouthCourt",(-9.,-4.,0.),3.6,2.55,.14,(0.,4.,0.),2.7,2.65,.16),
)
def cases():
    out=[]
    for n,(label,base,l,h,t,origin,length,height,thick) in enumerate(SCENES,1):
        x,y,z=origin
        fmt=lambda v:format(v,"g")
        pos=lambda v:"("+", ".join(map(fmt,v))+")"
        out.append({"id":f"OWN-REF-TRANS-{n:03d}","operation":"CREATE_WALL","label":label,
            "walls":[(label+" Boundary",base,l,h,t),(label+" Screen",(0.,0.,0.),2.,2.4,.15)],
            "create":{"origin":origin,"length":length,"height":height,"thickness":thick},
            "instruction":f"On Level 1 create exactly one freestanding straight wall from {pos(origin)} to {pos((x+length,y,z))} metres, {fmt(height)} m high and {fmt(thick)} m thick, with thickness extending in positive Y. Preserve all existing objects, identities, geometry and relationships except the necessary containment membership."})
    return tuple(out)

def orders():
    n=len(f.CELLS);base=[0]
    for j in range(1,n):
        base.append((j+1)//2 if j%2==0 else n-(j+1)//2)
    # Williams sequence: 0,11,1,10,2,9,...,6 for even 12.
    rows=tuple(tuple(f.CELLS[(x+i)%n] for x in base) for i in range(n))
    need(all(Counter(r)==Counter(f.CELLS) for r in rows),"Roster imbalance")
    need(all(Counter(r[j] for r in rows)==Counter(f.CELLS) for j in range(n)),"Position imbalance")
    need(Counter((a,b) for r in rows for a,b in zip(r,r[1:]))==
         Counter((a,b) for a in f.CELLS for b in f.CELLS if a!=b),"Adjacency imbalance")
    return rows

def build(folder):
    need(digest(Path(core.__file__).read_bytes())==prev.CORE_SHA,"Core changed")
    need(digest(f.guide.GUIDE.read_bytes())==prev.GUIDE_SHA,"Clarification changed")
    old,_=historical.load()
    old_hash={r["source_sha256"] for r in old["slots"].values()}
    entries=[];requests={}
    for case,order in zip(cases(),orders(),strict=True):
        path=folder/case["id"];path.mkdir()
        source,b=prev.prepare(case,path)
        need(b.source_sha not in old_hash,"Previously evaluated source")
        cells={}
        for cell in order:
            d,t,a=cell.split("/")
            r=f.request(b,a,d,t)
            requests[case["id"]+"/"+cell]=r
            cells[cell]={"request_sha256":digest(p.render(r).encode()),
              "count_request_sha256":digest(p.render(p.count_request(r)).encode()),
              "base_sha256":digest(b.base(a)),"provider_input_count":None}
        entries.append({"task_id":case["id"],"case_spec":case,
            "case_spec_sha256":digest(json.dumps(case,sort_keys=True).encode()),
            "source_sha256":b.source_sha,"source_bytes":source.stat().st_size,
            "order":list(order),"cells":cells})
    need(len(requests)==144 and len({r["source_sha256"] for r in entries})==12,"Cohort drift")
    return entries,requests

def manifest(folder,tokenizer_python):
    entries,reqs=build(folder)
    texts={k:r["instructions"]+"\n"+r["input"] for k,r in reqs.items()}
    counts={};identity=None
    keys=list(texts)
    for start in range(0,len(keys),72):
        measured=own.reference_counts(tokenizer_python,{k:texts[k] for k in keys[start:start+72]})
        ident={k:v for k,v in measured.items() if k!="counts"}
        need(identity is None or ident==identity,"Tokenizer drift")
        identity=ident;counts.update(measured["counts"])
    for e in entries:
        for cell,row in e["cells"].items():
            n=counts[e["task_id"]+"/"+cell]
            row["local_reference_tokens"]={k:n[k] for k in identity["encoding_sha256"]}
            row["local_render_sha256"]=n["sha256"]
            need(all(0<v<=p.INPUT_CAP for v in row["local_reference_tokens"].values()),"Input cap")
    return {"status":"PROSPECTIVE_OFFLINE_NOT_APPROVED","protocol_id":"OWN-G3-REFERENCE-TRANSPORT-FACTORIAL-V1",
       "model":p.MODEL,"reasoning_effort":"low","task_count":12,"slots":144,
       "factors":{"representation":list(own.ARMS),"references":list(f.DOCS),"transport":list(f.TRANSPORTS)},
       "design":"12-cell Williams position and directed adjacency balance; 12 task-paired synthetic wall creations",
       "reference_sha256":{d:{k:digest(v) for k,v in f.references(d).items()} for d in f.DOCS},
       "historical_collection_sha256":historical.COLLECTION_SHA,"historical_evaluation_sha256":historical.EVALUATION_SHA,
       "oracle_sha256":prev.CORE_SHA,"cases":entries,"input_cap":p.INPUT_CAP,"output_cap":p.OUTPUT_CAP,
       "attempts_per_slot":1,"retries":0,"feedback_rounds":0,"concurrency":1,
       "reserve_micro":144*7500,"proposed_budget_usd":"1.20","approved_spend_usd":"0",
       "provider_calls":0,"live_launch_allowed":False,"actual_execution_authorized":False,
       "official_tasks_scored":0,"reference_tokenizer":identity,
       "analysis_unit":"12 paired tasks, not 144 independent observations"}

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--tokenizer-python",required=True);ap.add_argument("--write",action="store_true")
    args=ap.parse_args()
    with TemporaryDirectory() as t:r=manifest(Path(t),args.tokenizer_python)
    raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
    if args.write:
        with MANIFEST.open("xb") as h:h.write(raw)
    else:need(MANIFEST.read_bytes()==raw,"Manifest drift")
    print("MANIFEST_SHA256",digest(raw))
    for k in r["reference_tokenizer"]["encoding_sha256"]:
        n=[row["local_reference_tokens"][k] for e in r["cases"] for row in e["cells"].values()]
        print(k,min(n),max(n))
    print("SLOTS",r["slots"],"RESERVE",r["reserve_micro"])
if __name__=="__main__":main()
