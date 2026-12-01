"""Exact source-bound first external BIM-Edit LLM smoke, offline preparation.
The original IFC and grader stay local. The model sees a shared metadata-masked
observation; unmasked literal anchors still refer to the immutable original.
No provider client or candidate execution is used here.
"""
from __future__ import annotations
import argparse,json,re
from collections import Counter
from decimal import Decimal
from pathlib import Path
import ifcopenshell
from lxml import etree
from src.data.bim_edit import read_tasks,repo_asset_path,TASK_REV,MODEL_REV
from src.runner.compact_source_access_candidate import CompactSourceBundle
from src.runner.matched_source_access_candidate import render,_source_lines
from src.runner.own_common_runner import reference_counts
from src.runner.own_pilot_protocol_candidate import count_request,MODEL
from src.runner.one_shot_text_transport import need,digest
from tools import reference_transport_candidate as f

ROOT=Path(__file__).resolve().parents[1]
TASK="WAL-CRE-SPA-A-003"
SOURCE_SHA="e90e635629a85cf1942163db0f647a49edc6d24631ba72ec79a0381c9145a0de"
CONTROL=ROOT/"reports/bim_edit_original_pilot_managed_native_control_20261201.json"
CONTROL_SHA="7bedbb28eeb02b83ecf6839ae608434c91efb3a9c17743655ee8028895b3be86"
PLAN=ROOT/"manifests/pilot_36_candidate_v0.json"
MANIFEST=ROOT/"configs/external_bim_edit_smoke_v1.json"
ORDER=("D_MANAGED","I_NATIVE","D_FULL")
INPUT_CAP=160000
OUTPUT_CAP=6000
RESERVE_MICRO=39000
CAP_MICRO=150000
PROTOCOL="EXTERNAL-BIM-EDIT-SMOKE-V1"
LICENSE_README_SHA="8f0c7e5b67cd5f155f6570a713fd5f75ed8202614734e37df3566efa045460d2"
PRIVATE_CLASSES=("IfcPerson","IfcOrganization","IfcAddress","IfcExternalReference")
NOTICE=("All three arms receive exactly the same source observations. "
        "Certain incidental identity/address/external-reference records are withheld "
        "from full.xml and input.ifc; FILE_NAME and FILE_DESCRIPTION are withheld. "
        "The observations are not executable files. The immutable original is used "
        "by the trusted compiler and isolated native worker. For D_FULL the treatment "
        "base_sha256 names the original unmasked editable target; only exact literal "
        "anchors wholly within visible unmasked lines are allowed. Never use a "
        "WITHHELD marker as an edit anchor or attempt to edit/reconstruct its record. "
        "All other visible text is unchanged. Do not modify source metadata. "
        "No tool calls, feedback, hidden reference, retries or repairs.")

def _strings(v):
    if isinstance(v,str):yield v
    elif isinstance(v,(tuple,list)):
        for x in v:yield from _strings(x)

def mask_observation(source,bundle):
    m=ifcopenshell.open(str(source))
    # Only known incidental personal/address metadata, including repeated literal
    # occurrences elsewhere in the IFC; never publish these values in reports.
    sensitive={v.strip() for cl in ("IfcPerson","IfcAddress") for x in m.by_type(cl)
               for i,vv in enumerate(x) if x.attribute_name(i)!="Purpose"
               for v in _strings(vv) if len(v.strip())>=3}
    ids={x.id():x.is_a() for cl in PRIVATE_CLASSES for x in m.by_type(cl)}
    for x in m:
        if any(s.casefold() in v.casefold() for vv in x for v in _strings(vv) for s in sensitive):
            ids[x.id()]=x.is_a()
    need(ids and all(i>0 for i in ids),"No metadata review")
    # Exact line masking with original source geometry/IDs untouched.
    step=bundle.files["input.ifc"].raw
    graph=bundle.files["full.xml"].raw
    seen_step=Counter();seen_graph=Counter();header=Counter()
    out=[]
    for line in step.splitlines(keepends=True):
        mm=re.match(rb"^\s*#(\d+)\s*=",line)
        if mm and int(mm.group(1)) in ids:
            i=int(mm.group(1));need(line.rstrip().endswith(b";"),"Multiline STEP metadata")
            seen_step[i]+=1
            newline=b"\r\n" if line.endswith(b"\r\n") else b"\n" if line.endswith(b"\n") else b""
            line=f"/* WITHHELD metadata #{i} {ids[i]} */".encode()+newline
        else:
            hh=re.match(rb"^\s*(FILE_NAME|FILE_DESCRIPTION)\(",line)
            if hh:
                name=hh.group(1).decode();need(line.rstrip().endswith(b";"),"Multiline STEP header")
                header[name]+=1
                newline=b"\r\n" if line.endswith(b"\r\n") else b"\n" if line.endswith(b"\n") else b""
                line=f"/* WITHHELD metadata {name} */".encode()+newline
        out.append(line)
    step_view=b"".join(out)
    out=[]
    for line in graph.splitlines(keepends=True):
        mm=re.search(rb'\bid="(\d+)"',line)
        if mm and int(mm.group(1)) in ids:
            i=int(mm.group(1))
            node=etree.fromstring(line.strip())
            need(etree.QName(node).localname==ids[i] and not len(node),"Unexpected XML metadata record")
            seen_graph[i]+=1
            line=f'  <!-- WITHHELD metadata id="{i}" class="{ids[i]}" -->\n'.encode()
        out.append(line)
    graph_view=b"".join(out)
    need(set(seen_step)==set(seen_graph)==set(ids) and all(v==1 for v in seen_step.values())
         and all(v==1 for v in seen_graph.values()) and header=={"FILE_NAME":1,"FILE_DESCRIPTION":1},
         "Metadata masking coverage mismatch")
    views={"full.xml":graph_view,"input.ifc":step_view,"managed.xml":bundle.files["managed.xml"].raw}
    # Case-insensitive lexical check of the known nontrivial personal/address
    # strings. This is a bounded minimization review, not certified anonymity.
    for v in views.values():
        text=v.decode("utf8").casefold()
        need(not any(s.casefold() in text for s in sensitive),"Known private literal remains")
    return views,tuple(sorted(ids)),{k:digest(v) for k,v in views.items()}

def protected_graph_unchanged(base,final,ids):
    def fields(raw):
        r=etree.fromstring(raw)
        return {int(n.get("id")):(n.tag,dict(n.attrib))
                for sect in r for n in sect
                if (n.get("id") or "").isdigit() and int(n.get("id")) in ids}
    need(fields(base)==fields(final) and len(fields(base))==len(ids),"Protected metadata changed")

class Inputs:
    def __init__(self):
        need(digest(CONTROL.read_bytes())==CONTROL_SHA,"External control drift")
        self.control=json.loads(CONTROL.read_bytes())
        plan=json.loads(PLAN.read_bytes())
        need(len(plan["tasks"])==36 and TASK in {t["task_id"] for t in plan["tasks"]},"Frozen pilot roster drift")
        row=next(t for t in read_tasks(ROOT/"data/tasks.jsonl") if t["task_id"]==TASK)
        self.source=ROOT/"data/ifc"/repo_asset_path(row["input_ifc"])
        need(self.source.is_file() and not self.source.is_symlink() and digest(self.source.read_bytes())==SOURCE_SHA,"Original source drift")
        self.public={"task_id":TASK,"instruction":row["prompt"],"input_file":"input.ifc"}
        self.bundle=CompactSourceBundle(self.source,self.public,source_sha=SOURCE_SHA)
        self.views,self.protected_ids,self.view_hashes=mask_observation(self.source,self.bundle)
        self.requests={}
        for arm in ORDER:
            r=f.request(self.bundle,arm,"current","exact")
            r["instructions"]=r["instructions"].replace("public OWN task","public BIM-Edit task")
            r["max_output_tokens"]=OUTPUT_CAP
            p=json.loads(r["input"]);shared=p["shared"]
            for name,raw in self.views.items():shared["source_text"][name]=raw.decode("utf8")
            shared["source_catalog"]=[{"filename":n,"sha256":digest(t.encode()),
                "utf8_bytes":len(t.encode()),"line_count":len(_source_lines(t.encode()))}
                for n,t in shared["source_text"].items()]
            shared["guidance"]=NOTICE
            if arm=="D_FULL":
                p["treatment"]["authoring"]+=(" The displayed full.xml is a metadata-masked view. "
                    "Use the original base hash below and only unmasked literal anchors.")
                p["treatment"]["observed_view_sha256"]=self.view_hashes["full.xml"]
            r["input"]=render(p);self.requests[arm]=r
        pp=[json.loads(r["input"])["shared"] for r in self.requests.values()]
        need(all(x==pp[0] for x in pp),"Shared observations differ")
        self.shared_sha=digest(render(pp[0]).encode())
    def entries(self):
        return {a:{"request_sha256":digest(render(r).encode()),
            "count_request_sha256":digest(render(count_request(r)).encode()),
            "base_sha256":digest(self.bundle.base(a))}
            for a,r in self.requests.items()}
    def verify(self,manifest):
        need(manifest["protocol_id"]==PROTOCOL and manifest["model"]==MODEL and
             manifest["task_id"]==TASK and manifest["source_sha256"]==SOURCE_SHA and
             manifest["original_36_roster_sha256"]==digest(PLAN.read_bytes()) and
             manifest["shared_sha256"]==self.shared_sha and
             manifest["protected_ids"]==list(self.protected_ids) and
             manifest["observation_sha256"]==self.view_hashes and
             manifest["order"]==list(ORDER) and manifest["input_cap"]==INPUT_CAP and
             manifest["output_cap"]==OUTPUT_CAP and manifest["reserve_micro_per_slot"]==RESERVE_MICRO and
             manifest["proposed_cap_micro"]==CAP_MICRO and
             manifest["approved_spend_usd"]=="0" and not manifest["live_launch_allowed"] and
             digest(self.source.read_bytes())==SOURCE_SHA and
             all({k:manifest["arms"][a][k] for k in e}==e for a,e in self.entries().items()),
             "Frozen external request or scope drift")
        return manifest
    def manifest(self,tokenizer):
        m=reference_counts(tokenizer,{a:r["instructions"]+"\n"+r["input"] for a,r in self.requests.items()})
        entries=self.entries()
        for a,row in m["counts"].items():
            need(max(row[e] for e in m["encoding_sha256"])<=INPUT_CAP,"Reference token cap exceeded")
            entries[a]["local_rendered_tokens"]={e:row[e] for e in m["encoding_sha256"]}
            entries[a]["local_render_sha256"]=row["sha256"]
        return {"protocol_id":PROTOCOL,"status":"PROPOSED_EXTERNAL_SINGLE_TASK_NO_LAUNCH",
                "task_id":TASK,"source_sha256":SOURCE_SHA,"task_revision":TASK_REV,"model_revision":MODEL_REV,
                "public_prompt_sha256":digest(self.public["instruction"].encode()),
                "original_36_roster_sha256":digest(PLAN.read_bytes()),"control_sha256":CONTROL_SHA,
                "publisher_license":"CC BY 4.0","publisher_readme_sha256":LICENSE_README_SHA,
                "publisher_original_bytes_match_verified_20261201":True,
                "source_specific_third_party_rights_certified":False,
                "source_original_remains_local":True,"known_metadata_minimization_only_not_certified_anonymous":True,
                "protected_ids":list(self.protected_ids),"observation_sha256":self.view_hashes,
                "shared_sha256":self.shared_sha,"references":"current","transport":"exact",
                "model":MODEL,"reasoning_effort":"low","order":list(ORDER),"arms":entries,
                "input_cap":INPUT_CAP,"output_cap":OUTPUT_CAP,
                "rates_per_million":{"input":"0.10","output":"0.50","cached":"0.01","write_30m":"0.125","count_contingency":"0.10"},
                "reserve_micro_per_slot":RESERVE_MICRO,"reserve_micro_total":3*RESERVE_MICRO,
                "proposed_cap_micro":CAP_MICRO,"approved_spend_usd":"0","live_launch_allowed":False,
                "candidate_execution_authorized":False,"actual_provider_calls":0,
                "actual_provider_tokens":None,"metric_origin":"independent-reimplementation",
                "official_equivalence":False,"scope":"one original public task; exploratory three-arm smoke only",
                "provider_transfer_approval_required":True,
                "tokenizer":{k:v for k,v in m.items() if k!="counts"}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--tokenizer-python",type=Path);p.add_argument("--write",action="store_true")
    p.add_argument("--check",action="store_true");a=p.parse_args()
    b=Inputs()
    if a.write:
        need(a.tokenizer_python is not None,"Tokenizer required")
        m=b.manifest(a.tokenizer_python);raw=(json.dumps(m,sort_keys=True,indent=2)+"\n").encode()
        with MANIFEST.open("xb") as h:h.write(raw)
    m=b.verify(json.loads(MANIFEST.read_bytes()))
    if a.check and a.tokenizer_python:
        need(b.manifest(a.tokenizer_python)==m,"Reference count drift")
    print("MANIFEST_SHA256",digest(MANIFEST.read_bytes()),flush=True)
    print(json.dumps({k:m[k] for k in ("task_id","protected_ids","input_cap","output_cap","reserve_micro_total","proposed_cap_micro","arms","status")},sort_keys=True),flush=True)

if __name__=="__main__":main()
