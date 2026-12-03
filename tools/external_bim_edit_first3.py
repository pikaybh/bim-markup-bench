"""Three-task first tranche of frozen external cohort, exact original requests.
Uses the same fixed root as full cohort deliberately: full replay is blocked by
a different policy/claim. A later tranche must exclude every attempted slot.
"""
import argparse,json,os
from datetime import datetime,timezone,timedelta
from tools import external_bim_edit_cohort_live as c

d=c.d;live=c.live;p=c.p;need=c.need;digest=c.digest
MODE="EXTERNAL_BIM_EDIT_FIRST_3_V1"
CAP=600000
TASKS=("WIN-CRE-DIR-A-001","DOR-DEL-DIR-A-001","WIN-UPD-DIR-A-002")
SCOPE="FIRST_3_PUBLIC_BIM_EDIT_TASKS_9_SLOT_COLLECTION_ONLY"
RESERVE=c.RESERVE
local_root=c.local_root

class Inputs:
    def __init__(self):
        self.full=c.Inputs()
        self.order=tuple(s for s in self.full.order if s.split("/")[0] in TASKS)
        self.requests={s:self.full.requests[s] for s in self.order}
        self.entries={s:self.full.entries[s] for s in self.order}
        self.by_slot={s:self.full.by_slot[s] for s in self.order}
        self.scope_sha=digest(d.render({"screen_sha256":c.SCREEN_SHA,"rights_sha256":c.RIGHTS_SHA,
          "order":list(self.order),"arms":self.entries,"cap_micro":CAP,"reserve_micro":RESERVE}).encode())
        self.verify()
    def verify(self):
        self.full.verify()
        chosen=tuple(next(r["task_id"] for r in self.full.tasks if r["operation"]==op) for op in ("create","delete","update"))
        need(chosen==TASKS and len(self.order)==9 and tuple(self.requests)==self.order
             and self.order==tuple(s for s in self.full.order if s.split("/")[0] in TASKS)
             and RESERVE*9==553500<=CAP,"First tranche roster drift")
        for s in self.order:
            need(self.requests[s]==self.full.requests[s] and self.entries[s]==self.full.entries[s]
                 and self.by_slot[s]==self.full.by_slot[s],"Tranche request drift")
        need(self.scope_sha==digest(d.render({"screen_sha256":c.SCREEN_SHA,"rights_sha256":c.RIGHTS_SHA,
          "order":list(self.order),"arms":self.entries,"cap_micro":CAP,"reserve_micro":RESERVE}).encode()),"Scope drift")
        return {"arms":self.entries}

def approval(root,sha,i):
    i.verify()
    need(root==local_root() and root.is_dir(),"Fixed root required")
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"Approval absent")
    raw=path.read_bytes();need(digest(raw)==sha,"Approval hash mismatch")
    obj=c.crud.loads(raw)
    exact={"protocol_id":MODE,"screen_sha256":c.SCREEN_SHA,"publisher_identity_sha256":c.RIGHTS_SHA,
           "scope_sha256":i.scope_sha,"model":p.MODEL,"approved_scope":SCOPE,"max_token_cost_usd":"0.60",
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
    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":c.SCREEN_SHA,"rights_sha256":c.RIGHTS_SHA,
           "scope_sha256":self.inputs.scope_sha,"approval_sha256":self.approval_sha,
           "order":list(self.order),"cap_micro":CAP,"reserve_micro":RESERVE,
           "rates_per_million":c.old.RATES,"cache_policy":live.CACHE_POLICY})
    def recheck(self):
        self._check_marker()
        need(self.db.is_file() and approval(self.root,self.approval_sha,self.inputs)==self.approval,"Approval or run changed")
    def snapshot(self):
        q=super().snapshot();q["mode"]=MODE;q["approved_spend_usd"]="0.60";return q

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
        print(json.dumps({"scope_sha256":i.scope_sha,"order":i.order,"reserve_micro":9*RESERVE,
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
            if q["blocked"] or terminal==9:break
        return 2 if q["blocked"] else 0
    finally:tr.close()
if __name__=="__main__":raise SystemExit(main())
