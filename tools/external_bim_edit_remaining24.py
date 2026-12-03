"""Disjoint continuation of the frozen 11-task cohort. Never replays first nine."""
import argparse,json,os
from pathlib import Path
from datetime import datetime,timezone,timedelta
from tools import external_bim_edit_cohort_live as c
from tools import evaluate_external_bim_edit_first3 as prior

d=c.d;live=c.live;p=c.p;need=c.need;digest=c.digest
MODE="EXTERNAL_BIM_EDIT_REMAINING_24_V1"
CAP=1500000
COLLECTION_PIN="00aedd8239e36037cce1f4966983fdf1d65dffc885229e5541a5eac43748706f"
EVALUATION_PIN="0f2cf8addf07aad1fbaa67dab9bb5a1f2930b0b13054b79dd3603ebcd23137c4"
CONTINUATION_PIN="9989f2950c36ad83181b1959439f98a966ddec64e3d69b199aa6793148aa5f62"
def prior_pins():
    for path,pin in ((prior.COLLECTION,COLLECTION_PIN),(prior.EVALUATION,EVALUATION_PIN),(prior.CONTINUATION,CONTINUATION_PIN)):
        need(digest(path.read_bytes())==pin,"Prior evidence drift")
def local_root():
    root=c.local_root()
    need(root.is_dir() and live._ordinary(root),"Original tranche missing")
    child=root/"remaining24-v1"
    need(not child.is_symlink() and (not child.exists() or (child.is_dir() and live._ordinary(child))),"Unsafe continuation root")
    return child
SCOPE="REMAINING_8_PUBLIC_BIM_EDIT_TASKS_24_SLOT_COLLECTION_ONLY"
RESERVE=c.RESERVE


class Inputs:
    def __init__(self):
        prior_pins()
        first,verified,_=prior.audit()
        need(verified==json.loads(prior.COLLECTION.read_bytes()),"Prior original receipts differ")
        plan=json.loads(prior.CONTINUATION.read_bytes())
        need(prior.continuation(first,verified)==plan,"Continuation roster mismatch")
        self.full=first.full
        self.done=tuple(first.order)
        self.order=tuple(r["slot"] for r in plan["remaining_slots"])
        self.prior_ids={r["receipt"]["response_id_sha256"] for r in verified["slots"].values()}
        self.prior_accounted=verified["cost"]["rounded_accounted_micro_usd"]
        self.requests={s:self.full.requests[s] for s in self.order}
        self.entries={s:self.full.entries[s] for s in self.order}
        self.by_slot={s:self.full.by_slot[s] for s in self.order}
        self.scope_sha=digest(d.render({"screen_sha256":c.SCREEN_SHA,"rights_sha256":c.RIGHTS_SHA,
          "order":list(self.order),"arms":self.entries,"cap_micro":CAP,"reserve_micro":RESERVE,"prior_continuation_sha256":CONTINUATION_PIN}).encode())
        self.verify()
    def verify(self):
        self.full.verify()
        prior_pins()
        plan=json.loads(prior.CONTINUATION.read_bytes())
        need(self.done==tuple(r["slot"] for r in plan["completed_slots"]) and
             self.order==tuple(r["slot"] for r in plan["remaining_slots"]) and
             len(self.done)==9 and len(self.order)==24 and tuple(self.requests)==self.order and
             not set(self.done)&set(self.order) and set(self.done)|set(self.order)==set(self.full.order)
             and self.order==tuple(s for s in self.full.order if s not in self.done)
             and RESERVE*24==1476000<=CAP and self.prior_accounted+CAP<=c.CAP,
             "Continuation scope drift")
        for r in plan["remaining_slots"]:
            e=self.entries[r["slot"]]
            need(e["request_sha256"]==r["request_sha256"] and e["count_request_sha256"]==r["count_request_sha256"],"Remaining request hash drift")
        for s in self.order:
            need(self.requests[s]==self.full.requests[s] and self.entries[s]==self.full.entries[s]
                 and self.by_slot[s]==self.full.by_slot[s],"Tranche request drift")
        need(self.scope_sha==digest(d.render({"screen_sha256":c.SCREEN_SHA,"rights_sha256":c.RIGHTS_SHA,
          "order":list(self.order),"arms":self.entries,"cap_micro":CAP,"reserve_micro":RESERVE,"prior_continuation_sha256":CONTINUATION_PIN}).encode()),"Scope drift")
        return {"arms":self.entries}

def approval(root,sha,i):
    i.verify()
    need(root==local_root() and root.is_dir(),"Fixed root required")
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"Approval absent")
    raw=path.read_bytes();need(digest(raw)==sha,"Approval hash mismatch")
    obj=c.crud.loads(raw)
    exact={"protocol_id":MODE,"screen_sha256":c.SCREEN_SHA,"publisher_identity_sha256":c.RIGHTS_SHA,
           "scope_sha256":i.scope_sha,"model":p.MODEL,"approved_scope":SCOPE,"max_token_cost_usd":"1.50",
           "rates_per_million":c.old.RATES,"cache_policy":live.CACHE_POLICY,"authorize_collection":True,
           "authorize_masked_public_observation_transfer":True,"public_license_basis_and_metadata_limits_reviewed":True,
           "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,"authorize_candidate_execution":False}
    extra={"operator","approved_at_utc","expires_at_utc","organization","project"}
    need(type(obj) is dict and set(obj)==set(exact)|extra and all(type(obj[k]) is type(v) and obj[k]==v for k,v in exact.items()),"Approval scope mismatch")
    need(type(obj["operator"]) is str and 0<len(obj["operator"].strip())<=100,"Named operator required")
    t0,t1=live._date(obj["approved_at_utc"]),live._date(obj["expires_at_utc"])
    need(t0<=datetime.now(timezone.utc)<t1 and t1-t0<=timedelta(hours=24),"Approval expired")
    cfg=live.configured_credentials()
    need(all(obj[k]==cfg[k] for k in ("organization","project")),"Routing mismatch")
    return obj

class Ledger(c.Ledger):
    cap_micro=CAP
    def __init__(self,root,i,sha):
        self.root=root;self.inputs=i;self.order=i.order;self.approval_sha=sha
        self.approval=approval(root,sha,i)
        self._wire_consumed=set();self._receipt_cache={}
        self.marker=root/"run-claimed.json";self.db=root/"collection.sqlite3"
        self.marker_bytes=d.render({"mode":MODE,"manifest_sha256":c.SCREEN_SHA,"scope_sha256":i.scope_sha,"approval_sha256":sha}).encode()
        self._safe_paths();self._initializing=not self.marker.exists()
        if self._initializing:
            need(not self.db.exists(),"Unclaimed database")
            with self.marker.open("xb") as h:
                h.write(self.marker_bytes);h.flush();os.fsync(h.fileno())
        else:need(self.db.is_file(),"Claimed database missing; no restart")
        try:d.Ledger.__init__(self,self.db,i)
        finally:self._initializing=False
    def _safe_paths(self):
        need(self.root==local_root() and self.root.is_dir() and live._ordinary(self.root),"Unsafe root")
        for path in (self.marker,self.db,Path(str(self.db)+"-wal"),Path(str(self.db)+"-shm"),Path(str(self.db)+"-journal")):
            need(not path.is_symlink() and (not path.exists() or (path.is_file() and live._ordinary(path))),"Unsafe artifact")
    def _price(self,slot,count,body,previous):
        return super()._price(slot,count,body,list(previous)+list(self.inputs.prior_ids))
    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":c.SCREEN_SHA,"rights_sha256":c.RIGHTS_SHA,
           "scope_sha256":self.inputs.scope_sha,"approval_sha256":self.approval_sha,
           "order":list(self.order),"cap_micro":CAP,"reserve_micro":RESERVE,
           "rates_per_million":c.old.RATES,"cache_policy":live.CACHE_POLICY})
    def recheck(self):
        self._check_marker()
        need(self.db.is_file() and approval(self.root,self.approval_sha,self.inputs)==self.approval,"Approval or run changed")
    def snapshot(self):
        q=super().snapshot();q["mode"]=MODE;q["approved_spend_usd"]="1.50";return q

class Transport(live.LiveTransport):
    def _require_ledger(self,l):need(type(l) is Ledger,"Approved tranche ledger required")

def collect_next(l,tr):
    need(type(l) is Ledger and type(tr) is Transport and tr.ledger is l,"Transport binding")
    q=l.snapshot()
    if q["blocked"]:return q
    row=next((r for r in q["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return q
    slot=row["arm"]
    if row["state"]=="RESERVED_UNSENT":
        l.claim(slot,"COUNT")
        try:raw=tr.send(slot,"COUNT")
        except Exception:
            l.unknown(slot,"COUNT");return l.snapshot()
        if not l.settle_count(slot,raw):return l.snapshot()
    l.claim(slot,"GENERATION")
    try:raw=tr.send(slot,"GENERATION")
    except Exception:
        l.unknown(slot,"GENERATION");return l.snapshot()
    l.settle_generation(slot,raw)
    return l.snapshot()

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--collect",action="store_true");ap.add_argument("--approval-sha256")
    a=ap.parse_args();i=Inputs();root=local_root()
    if not a.collect:
        print(json.dumps({"scope_sha256":i.scope_sha,"order":i.order,"reserve_micro":24*RESERVE,
            "cap_micro":CAP,"existing_run":root.exists(),"provider_calls":0},sort_keys=True));return 0
    need(a.approval_sha256 is not None,"Explicit approval required")
    l=Ledger(root,i,a.approval_sha256);tr=Transport(l)
    try:
        for _ in i.order:
            q=collect_next(l,tr)
            terminal=sum(r["state"] in d.TERMINAL for r in q["rows"])
            print(json.dumps({"terminal":terminal,"states":[r["state"] for r in q["rows"]],
               "accounted_micro":q["accounted_with_count_contingency_micro_usd"],
               "reserve_micro":q["reserved_estimated_micro_usd"],"blocked":q["blocked"]}),flush=True)
            if q["blocked"] or terminal==24:break
        return 2 if q["blocked"] else 0
    finally:tr.close()
if __name__=="__main__":raise SystemExit(main())
