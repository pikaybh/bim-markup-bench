"""Guarded v2 collection only. New explicit approval required; no grading or execution."""
import argparse,json,os
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tools import external_bim_edit_v2_candidate as v
from tools import external_bim_edit_cohort_live as c
from tools import evaluate_external_bim_edit_first3 as first
from tools import evaluate_external_bim_edit_remaining24 as remaining
from tools import external_bim_edit_remaining24 as prior
d=c.d;live=c.live;p=c.p;need=c.need;digest=c.digest
PIN="71d371e14789f35991a929ba43645536b957fd50849bd23258c800c5a598029e"
MODE="EXTERNAL_BIM_EDIT_DEVELOPMENT_V2_COLLECTION"
SCOPE="DEVELOPMENT_RETEST_11_PUBLIC_TASKS_33_NEW_GENERATIONS_AND_COUNTS_ONLY"
DIRECTORY="bim-markup-bench-external-bim-edit-development-v2"
CAP=2300000;RESERVE=c.RESERVE
FIRST_PIN=prior.COLLECTION_PIN
REMAINING_PIN="757f321519515481346ccbdf2efe95b267605e184e0c2981e8835b777f126bab"

class Inputs(v.Inputs):
    def __init__(self):
        super().__init__()
        raw=v.MANIFEST.read_bytes();need(digest(raw)==PIN,"New manifest drift")
        self.m=json.loads(raw)
        self.prior_ids=self.previous_ids()
        self.verify()
    @staticmethod
    def previous_ids():
        ids=[]
        for path,pin in ((first.COLLECTION,FIRST_PIN),(remaining.COLLECTION,REMAINING_PIN)):
            raw=path.read_bytes();need(digest(raw)==pin,"Historical collection drift")
            ids.extend(r["receipt"]["response_id_sha256"] for r in json.loads(raw)["slots"].values())
        need(len(ids)==len(set(ids))==33,"Historical receipt inventory drift")
        return set(ids)
    def verify(self):
        v.stable_env()
        need(digest(v.MANIFEST.read_bytes())==PIN and digest(v.HISTORICAL.read_bytes())==v.HISTORICAL_SHA and
             digest(c.RIGHTS.read_bytes())==c.RIGHTS_SHA and digest(c.screen.REPORT.read_bytes())==c.SCREEN_SHA and
             digest(c.s.PLAN.read_bytes())==c.screen.ROSTER_SHA and digest((c.s.ROOT/"data/tasks.jsonl").read_bytes())==c.screen.TASKS_SHA,
             "Manifest, history or source scope drift")
        need(self.prior_ids==self.previous_ids(),"Prior receipts drift")
        m=self.m
        need(m==json.loads(v.MANIFEST.read_bytes()) and len(self.order)==33 and tuple(m["order"])==self.order==tuple(self.requests) and
            m["model"]==p.MODEL and m["result_ifc_byte_cap_all_arms"]==v.MAX_RESULT_BYTES and
            m["input_token_cap"]==c.screen.INPUT_CAP and m["output_token_cap"]==c.screen.OUTPUT_CAP and
            m["total_hypothetical_reserve_micro"]==33*RESERVE<=CAP and not m["candidate_execution_authorized"] and
            not m["confirmatory_or_heldout"],"V2 protocol drift")
        need(all(digest((v.ROOT/f).read_bytes())==h for f,h in m["engine_sha256"].items()) and
             digest(v.GUIDE.read_bytes())==m["reference_sha256"]["external_declarative.md"] and
             digest(v.api.REFERENCE.read_bytes())==v.PYTHON_SHA,"Reference or engine drift")
        need(c.old.RATES=={"input":str(p.INPUT_RATE),"output":str(p.OUTPUT_RATE),"cached":str(live.CACHE_READ_RATE),
            "write_30m":str(live.CACHE_WRITE_RATE),"count_contingency":str(live.COUNT_ALLOWANCE_RATE)},"Pricing drift")
        for src,sha in self.original.sources.values():need(digest(src.read_bytes())==sha,"Source drift")
        for slot in self.order:
            req=self.requests[slot];e=m["arms"][slot];item,arm=self.by_slot[slot]
            need(digest(d.render(req).encode())==e["request_sha256"] and
                digest(d.render(p.count_request(req)).encode())==e["count_request_sha256"] and
                digest(item.bundle.base(arm))==e["base_sha256"] and item.bundle.source_sha==e["source_sha256"] and
                digest(d.render(json.loads(req["input"])["shared"]).encode())==e["shared_sha256"]==m["common_sha256"][slot.split("/")[0]] and
                e["request_sha256"]!=self.original.entries[slot]["request_sha256"],"Request or shared input drift")
        return m

def local_root():
    raw=os.environ.get("LOCALAPPDATA","");base=Path(raw)
    need(bool(raw) and base.is_absolute() and base.is_dir() and live._ordinary(base),"Private root unavailable")
    root=base/DIRECTORY
    need(not root.is_symlink() and not root.resolve().is_relative_to(v.ROOT.resolve()) and
        (not root.exists() or (root.is_dir() and live._ordinary(root))),"Unsafe v2 root")
    return root

def approval(root,sha,i):
    i.verify();need(root==local_root() and root.is_dir(),"Fixed v2 root required")
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"New v2 approval absent")
    raw=path.read_bytes();need(digest(raw)==sha,"Approval hash mismatch")
    a=c.crud.loads(raw)
    exact={"protocol_id":v.PROTOCOL,"manifest_sha256":PIN,"historical_result_sha256":v.HISTORICAL_SHA,
           "publisher_identity_sha256":c.RIGHTS_SHA,"model":p.MODEL,"approved_scope":SCOPE,"max_token_cost_usd":"2.30",
           "rates_per_million":c.old.RATES,"cache_policy":live.CACHE_POLICY,"authorize_collection":True,
           "authorize_masked_public_observation_transfer":True,"public_license_basis_and_metadata_limits_reviewed":True,
           "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,"authorize_candidate_execution":False}
    extra={"operator","approved_at_utc","expires_at_utc","organization","project"}
    need(type(a) is dict and set(a)==set(exact)|extra and all(type(a[k]) is type(x) and a[k]==x for k,x in exact.items()),"New v2 approval scope mismatch")
    need(type(a["operator"]) is str and 0<len(a["operator"].strip())<=100,"Named operator required")
    t0,t1=live._date(a["approved_at_utc"]),live._date(a["expires_at_utc"])
    need(t0<=datetime.now(timezone.utc)<t1 and t1-t0<=timedelta(hours=24),"Approval expired")
    cfg=live.configured_credentials();need(all(a[k]==cfg[k] for k in ("organization","project")),"Routing mismatch")
    return a

class Ledger(c.Ledger):
    manifest_sha=PIN;cap_micro=CAP
    def __init__(self,root,i,sha):
        need(type(i) is Inputs,"V2 inputs required")
        self.root=root;self.inputs=i;self.order=i.order;self.approval_sha=sha
        self.approval=approval(root,sha,i)
        self._wire_consumed=set();self._receipt_cache={}
        self.marker=root/"run-claimed.json";self.db=root/"collection.sqlite3"
        self.marker_bytes=d.render({"mode":MODE,"manifest_sha256":PIN,"approval_sha256":sha}).encode()
        self._safe_paths();self._initializing=not self.marker.exists()
        if self._initializing:
            need(not self.db.exists(),"Unclaimed database")
            with self.marker.open("xb") as h:h.write(self.marker_bytes);h.flush();os.fsync(h.fileno())
        else:need(self.db.is_file(),"Claimed database missing; no restart")
        try:d.Ledger.__init__(self,self.db,i)
        finally:self._initializing=False
    def _safe_paths(self):
        need(self.root==local_root() and self.root.is_dir() and live._ordinary(self.root),"Unsafe v2 root")
        for path in (self.marker,self.db,Path(str(self.db)+"-wal"),Path(str(self.db)+"-shm"),Path(str(self.db)+"-journal")):
            need(not path.is_symlink() and (not path.exists() or (path.is_file() and live._ordinary(path))),"Unsafe v2 artifact")
    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":PIN,"historical_result_sha256":v.HISTORICAL_SHA,
            "approval_sha256":self.approval_sha,"order":list(self.order),"cap_micro":CAP,"reserve_micro":RESERVE,
            "rates_per_million":c.old.RATES,"cache_policy":live.CACHE_POLICY})
    def _price(self,slot,count,body,prior_ids):
        return super()._price(slot,count,body,list(prior_ids)+list(self.inputs.prior_ids))
    def recheck(self):
        self._check_marker()
        need(self.db.is_file() and approval(self.root,self.approval_sha,self.inputs)==self.approval,"V2 approval or run changed")
    def snapshot(self):
        q=super().snapshot();q["mode"]=MODE;return q

class Transport(live.LiveTransport):
    def _require_ledger(self,l):need(type(l) is Ledger,"Approved v2 ledger required")

def collect_next(l,tr):
    need(type(l) is Ledger and type(tr) is Transport and tr.ledger is l,"V2 transport binding")
    q=l.snapshot()
    if q["blocked"]:return q
    row=next((r for r in q["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return q
    slot=row["arm"]
    if row["state"]=="RESERVED_UNSENT":
        l.claim(slot,"COUNT")
        try:raw=tr.send(slot,"COUNT")
        except Exception:l.unknown(slot,"COUNT");return l.snapshot()
        if not l.settle_count(slot,raw):return l.snapshot()
    l.claim(slot,"GENERATION")
    try:raw=tr.send(slot,"GENERATION")
    except Exception:l.unknown(slot,"GENERATION");return l.snapshot()
    l.settle_generation(slot,raw)
    return l.snapshot()

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--collect",action="store_true");ap.add_argument("--approval-sha256")
    a=ap.parse_args();i=Inputs();root=local_root()
    if not a.collect:
        print(json.dumps({"manifest_sha256":PIN,"slots":len(i.order),"approved_spend_usd":"0","cap_micro":CAP,
            "reserve_micro":33*RESERVE,"approval_present":(root/"approval.json").is_file(),"provider_calls":0},sort_keys=True));return 0
    need(a.approval_sha256 is not None,"New explicit v2 approval required")
    l=Ledger(root,i,a.approval_sha256);tr=Transport(l)
    try:
        for _ in i.order:
            q=collect_next(l,tr)
            terminal=sum(r["state"] in d.TERMINAL for r in q["rows"])
            print(json.dumps({"terminal":terminal,"accounted_micro":q["accounted_with_count_contingency_micro_usd"],
                "reserve_micro":q["reserved_estimated_micro_usd"],"blocked":q["blocked"]}),flush=True)
            if q["blocked"] or terminal==33:break
        return 2 if q["blocked"] else 0
    finally:tr.close()
if __name__=="__main__":raise SystemExit(main())
