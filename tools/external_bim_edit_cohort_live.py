"""Approved multi-task external cohort collection; no automatic spend or evaluation.
Reuse the tested smoke receipt and guarded SDK implementation without altering its
frozen request identities, prior run directory or results.
"""
import argparse,json,os,sqlite3
from datetime import datetime,timezone,timedelta
from pathlib import Path
from types import SimpleNamespace
from tools import external_bim_edit_live as old
from tools import screen_external_bim_edit_36 as screen
from tools import external_bim_edit_smoke as s
from src.runner.one_shot_text_transport import need,digest
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_live_collection as live
from src.runner import own_crud_live_collection as crud
from src.runner import own_pilot_protocol_candidate as p
from src.data.bim_edit import read_tasks,repo_asset_path

MODE="EXTERNAL_BIM_EDIT_11_TASK_COHORT_V1"
PROTOCOL="EXTERNAL-BIM-EDIT-11-TASK-V1"
DIRECTORY="bim-markup-bench-external-bim-edit-11-task-v1"
SCREEN_SHA="25b082663a227ecb8db683065ddb989e9766a2407643bf0e5e4222b0386f8bfc"
RIGHTS=s.ROOT/"reports/external_bim_edit_eligible_publisher_identity_20261201.json"
RIGHTS_SHA="f3b019611d5d83145dea98b5b31f2f1a6f3a8690b3b5b7886feff0e5b4b8bd12"
CAP=2300000
RESERVE=screen.RESERVE_MICRO
# Rotate the arm order prospectively to reduce fixed position imbalance.
ORDERS=(("D_MANAGED","I_NATIVE","D_FULL"),("I_NATIVE","D_FULL","D_MANAGED"),
        ("D_FULL","D_MANAGED","I_NATIVE"))

class Inputs:
    def __init__(self):
        raw=screen.REPORT.read_bytes();need(digest(raw)==SCREEN_SHA,"Source screen drift")
        self.screen=json.loads(raw)
        self.rights=json.loads(RIGHTS.read_bytes())
        need(digest(RIGHTS.read_bytes())==RIGHTS_SHA and self.rights["screen_sha256"]==SCREEN_SHA,
             "Publisher evidence drift")
        need(digest(s.PLAN.read_bytes())==screen.ROSTER_SHA and
             digest((s.ROOT/"data/tasks.jsonl").read_bytes())==screen.TASKS_SHA,"Original roster drift")
        rows={r["task_id"]:r for r in read_tasks(s.ROOT/"data/tasks.jsonl")}
        self.tasks=[r for r in self.screen["rows"] if r["status"]=="LOCAL_REQUEST_READY_RIGHTS_AND_APPROVAL_PENDING"]
        self.requests={};self.entries={};self.by_slot={};self.sources={}
        rights={r["path"]:r for r in self.rights["files"]}
        need(len(self.tasks)==11 and len(rights)==9 and len({r["source_sha256"] for r in self.tasks})==9,
             "Unexpected cohort size")
        for n,r in enumerate(self.tasks):
            tid=r["task_id"];rr=rights[r["input_path"]]
            need(rr["published_bytes_match"] and rr["sha256"]==r["source_sha256"],"Original publisher byte mismatch")
            b,ids,hashes,reqs,shared=screen.row_inputs(rows[tid])
            source=s.ROOT/"data/ifc"/repo_asset_path(rows[tid]["input_ifc"])
            need(b.source_sha==r["source_sha256"] and list(ids)==r["protected_ids"] and
                 hashes==r["observation_sha256"] and shared==r["shared_sha256"],"Original observation drift")
            # Reconstruct original masked view using the tested function. No GT content.
            views,_,_=s.mask_observation(source,b)
            item=SimpleNamespace(bundle=b,source=source,views=views,protected_ids=ids)
            self.sources[tid]=(source,b.source_sha)
            for arm in ORDERS[n%3]:
                slot=tid+"/"+arm;req=reqs[arm];e=r["arms"][arm]
                need(digest(d.render(req).encode())==e["request_sha256"] and
                     digest(d.render(p.count_request(req)).encode())==e["count_request_sha256"] and
                     digest(b.base(arm))==e["base_sha256"],"Frozen request drift")
                self.requests[slot]=req;self.entries[slot]=e;self.by_slot[slot]=(item,arm)
        self.order=tuple(self.requests)
        self.verify()
    def verify(self):
        need(digest(screen.REPORT.read_bytes())==SCREEN_SHA and digest(RIGHTS.read_bytes())==RIGHTS_SHA
             and digest(s.PLAN.read_bytes())==screen.ROSTER_SHA and
             digest((s.ROOT/"data/tasks.jsonl").read_bytes())==screen.TASKS_SHA and
             len(self.order)==33 and tuple(self.requests)==self.order and RESERVE*33==2029500<=CAP,
             "Frozen scope drift")
        need(old.RATES=={"input":str(p.INPUT_RATE),"output":str(p.OUTPUT_RATE),"cached":str(live.CACHE_READ_RATE),
              "write_30m":str(live.CACHE_WRITE_RATE),"count_contingency":str(live.COUNT_ALLOWANCE_RATE)},
             "Unreviewed pricing")
        for src,sha in self.sources.values():need(digest(src.read_bytes())==sha,"Original source drift")
        for slot,req in self.requests.items():
            e=self.entries[slot];item,arm=self.by_slot[slot]
            need(digest(d.render(req).encode())==e["request_sha256"] and
                 digest(d.render(p.count_request(req)).encode())==e["count_request_sha256"] and
                 digest(item.bundle.base(arm))==e["base_sha256"],"Request drift")
        return {"arms":self.entries}

def local_root():
    raw=os.environ.get("LOCALAPPDATA","");base=Path(raw)
    need(bool(raw) and base.is_absolute() and base.is_dir() and live._ordinary(base),"Private root unavailable")
    root=base/DIRECTORY
    need(not root.is_symlink() and not root.resolve().is_relative_to(s.ROOT.resolve()) and
         (not root.exists() or (root.is_dir() and live._ordinary(root))),"Unsafe private root")
    return root

def approval(root,sha,inputs):
    inputs.verify()
    need(root==local_root() and root.is_dir(),"Fixed directory required")
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"New cohort approval absent")
    raw=path.read_bytes();need(digest(raw)==sha,"Approval hash mismatch")
    obj=crud.loads(raw)
    exact={"protocol_id":PROTOCOL,"screen_sha256":SCREEN_SHA,"publisher_identity_sha256":RIGHTS_SHA,
           "model":p.MODEL,"approved_scope":"11_PUBLIC_BIM_EDIT_TASKS_33_SLOT_COLLECTION_ONLY",
           "max_token_cost_usd":"2.30","rates_per_million":old.RATES,
           "cache_policy":live.CACHE_POLICY,"authorize_collection":True,
           "authorize_masked_public_observation_transfer":True,
           "public_license_basis_and_metadata_limits_reviewed":True,
           "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,
           "authorize_candidate_execution":False}
    extra={"operator","approved_at_utc","expires_at_utc","organization","project"}
    need(type(obj) is dict and set(obj)==set(exact)|extra and
         all(type(obj[k]) is type(v) and obj[k]==v for k,v in exact.items()),"Approval scope mismatch")
    need(type(obj["operator"]) is str and 0<len(obj["operator"].strip())<=100,"Named operator required")
    t0,t1=live._date(obj["approved_at_utc"]),live._date(obj["expires_at_utc"])
    need(t0<=datetime.now(timezone.utc)<t1 and t1-t0<=timedelta(hours=24),"Approval expired or future")
    cfg=live.configured_credentials()
    need(all(obj[k]==cfg[k] for k in ("organization","project")),"Provider routing mismatch")
    return obj

class Ledger(old.Ledger):
    cap_micro=CAP;reserve_micro=RESERVE;manifest_sha=SCREEN_SHA
    input_cap=screen.INPUT_CAP
    def __init__(self,root,inputs,sha):
        self.root=root;self.inputs=inputs;self.order=inputs.order;self.approval_sha=sha
        self.approval=approval(root,sha,inputs)
        self._wire_consumed=set();self._receipt_cache={}
        self.marker=root/"run-claimed.json";self.db=root/"collection.sqlite3"
        self.marker_bytes=d.render({"mode":MODE,"manifest_sha256":SCREEN_SHA,"approval_sha256":sha}).encode()
        self._safe_paths()
        self._initializing=not self.marker.exists()
        if self._initializing:
            need(not self.db.exists(),"Unclaimed database")
            with self.marker.open("xb") as h:
                h.write(self.marker_bytes);h.flush();os.fsync(h.fileno())
        else:need(self.db.is_file(),"Claimed database missing; no restart")
        try:d.Ledger.__init__(self,self.db,inputs)
        finally:self._initializing=False
    def _safe_paths(self):
        need(self.root==local_root() and self.root.is_dir() and live._ordinary(self.root),"Unsafe root")
        for path in (self.marker,self.db,Path(str(self.db)+"-wal"),Path(str(self.db)+"-shm"),Path(str(self.db)+"-journal")):
            need(not path.is_symlink() and (not path.exists() or (path.is_file() and live._ordinary(path))),"Unsafe artifact")
    def _frozen_requests(self,inputs):return inputs.requests,inputs.verify()
    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":SCREEN_SHA,"rights_sha256":RIGHTS_SHA,
          "approval_sha256":self.approval_sha,"order":list(self.order),"cap_micro":CAP,
          "reserve_micro":RESERVE,"rates_per_million":old.RATES,"cache_policy":live.CACHE_POLICY})
    def recheck(self):
        self._check_marker()
        need(self.db.is_file() and approval(self.root,self.approval_sha,self.inputs)==self.approval,
             "Approval or run changed")
    def _price(self,slot,count,body,prior):
        key=(slot,count,digest(body))
        item,arm=self.inputs.by_slot[slot]
        if key not in self._receipt_cache:
            self._receipt_cache[key]=old.priced_receipt(item,arm,count,body,
               input_cap=screen.INPUT_CAP,output_cap=screen.OUTPUT_CAP,reserve_micro=RESERVE,
               source_sha=item.bundle.source_sha)
        rec=self._receipt_cache[key]
        need(rec["response_id_sha256"] not in prior,"Duplicate response ID")
        return rec
    def snapshot(self):
        self.inputs.verify()
        q=d.Ledger.snapshot(self);q["mode"]=MODE;q["approval_sha256"]=self.approval_sha
        q["approved_spend_usd"]="2.30"
        q["reserved_estimated_micro_usd"]=q.pop("held_hypothetical_micro_usd")
        q["accounted_with_count_contingency_micro_usd"]=q.pop("accounted_hypothetical_micro_usd")
        q.pop("real_provider_calls");q.pop("model_launch_allowed")
        q["provider_invoice_reconciled"]=False
        return q

class Transport(live.LiveTransport):
    def _require_ledger(self,ledger):need(type(ledger) is Ledger,"Approved cohort ledger required")

def collect_next(ledger,tr):
    need(type(ledger) is Ledger and type(tr) is Transport and tr.ledger is ledger,"Transport binding")
    snapshot=ledger.snapshot()
    if snapshot["blocked"]:return snapshot
    row=next((r for r in snapshot["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return snapshot
    slot=row["arm"]
    if row["state"]=="RESERVED_UNSENT":
        ledger.claim(slot,"COUNT")
        try:raw=tr.send(slot,"COUNT")
        except Exception:
            ledger.unknown(slot,"COUNT");return ledger.snapshot()
        if not ledger.settle_count(slot,raw):return ledger.snapshot()
    ledger.claim(slot,"GENERATION")
    try:raw=tr.send(slot,"GENERATION")
    except Exception:
        ledger.unknown(slot,"GENERATION");return ledger.snapshot()
    ledger.settle_generation(slot,raw)
    return ledger.snapshot()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--collect",action="store_true")
    ap.add_argument("--approval-sha256");args=ap.parse_args()
    i=Inputs();root=local_root()
    if not args.collect:
        print(json.dumps({"status":"LOCAL_PREFLIGHT_ONLY","slots":len(i.order),"tasks":len(i.tasks),
                          "order":list(i.order),"approval_present":(root/"approval.json").is_file(),
                          "actual_provider_calls":0,"reserve_micro":RESERVE*len(i.order),"cap_micro":CAP},sort_keys=True))
        return 0
    need(args.approval_sha256 is not None,"New cohort approval required")
    l=Ledger(root,i,args.approval_sha256);tr=Transport(l)
    try:
        for _ in i.order:
            q=collect_next(l,tr)
            terminal=sum(r["state"] in d.TERMINAL for r in q["rows"])
            print(json.dumps({"terminal":terminal,"accounted_micro":q["accounted_with_count_contingency_micro_usd"],
                        "reserve_micro":q["reserved_estimated_micro_usd"],"blocked":q["blocked"]}),flush=True)
            if q["blocked"] or terminal==len(i.order):break
        return 2 if q["blocked"] else 0
    finally:tr.close()
if __name__=="__main__":raise SystemExit(main())
