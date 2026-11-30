"""Prospective nine-slot OWN CRUD collection. Default preflight is offline.

Separate ledger and explicit approval, exact frozen source and wire request
hashes, no replay after uncertain dispatch. Never executes model output.
"""
from contextlib import closing
from datetime import datetime,timezone,timedelta
from decimal import Decimal
import argparse,json,os,re
from pathlib import Path
from tempfile import TemporaryDirectory

from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_live_collection as live
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import need,digest,_pairs,_constant
from src.runner.own_crud_cohort_evaluator import PIN
from tools.own_crud_cohort_candidate import CASES,MANIFEST,prepare

ROOT=own.ROOT
PROTOCOL="OWN-G3-CRUD-LUNA-COLLECTION-V1"
PROPOSAL=ROOT/"configs/own_g3_crud_luna_collection_v1.json"
PROPOSAL_SHA="df6a01a1ec78eb2292e60f76cd6bb719315ed42b1534ddca10fcdcbd45990954"
DIRECTORY="bim-markup-bench-own-crud-luna-v1"
CAP=75000
RESERVE=live.CACHE_RESERVE_MICRO
MODE="OWN_CRUD_LUNA_COLLECTION_V1"

def loads(raw):
    return json.loads(raw.decode("utf8","strict"),object_pairs_hook=_pairs,
                      parse_int=d.response_integer,parse_constant=_constant)

class Inputs:
    def __init__(self,folder):
        raw=MANIFEST.read_bytes()
        need(digest(raw)==PIN,"Cohort changed")
        cohort=loads(raw)
        self.requests={};self.bundles={};self.sources={};self.entries={}
        for case,e in zip(CASES,cohort["cases"],strict=True):
            task=case["id"]
            need(task==e["task_id"] and digest(json.dumps(case,sort_keys=True).encode())==e["case_spec_sha256"],
                 "Task changed")
            path=folder/task;path.mkdir()
            source,b=prepare(case,path)
            need(b.source_sha==e["source_sha256"],"Source changed")
            for a in e["arm_order"]:
                slot=task+"/"+a
                req=p.request(b,a)
                need(digest(req["input"].encode())==e["arms"][a]["packet_sha256"],"Packet changed")
                self.requests[slot]=req;self.bundles[slot]=b;self.sources[slot]=source
                self.entries[slot]={"task_id":task,"arm":a,"source_sha256":b.source_sha,
                      "request_sha256":digest(d.render(req).encode()),
                      "count_request_sha256":digest(d.render(p.count_request(req)).encode())}
        self.order=tuple(self.requests)
        need(len(self.order)==9 and len(set(self.order))==9,"Wrong slot roster")

    def verify(self):
        raw=PROPOSAL.read_bytes()
        need(digest(raw)==PROPOSAL_SHA,"Collection proposal changed")
        m=loads(raw)
        need(m["cohort_sha256"]==PIN and m["protocol_id"]==PROTOCOL and
             m["model"]==p.MODEL and m["order"]==list(self.order) and
             m["reserve_micro_per_slot"]==RESERVE and m["cap_micro"]==CAP and
             m["approved"] is False and m["approved_spend_usd"]=="0","Invalid frozen proposal")
        for slot,e in self.entries.items():
            need(all(m["arms"][slot][k]==v for k,v in e.items()),"Slot request pin mismatch")
            need(digest(self.sources[slot].read_bytes())==e["source_sha256"],"Staged source changed")
            req=self.requests[slot]
            need(digest(d.render(req).encode())==e["request_sha256"] and
                 digest(d.render(p.count_request(req)).encode())==e["count_request_sha256"],
                 "In-memory request changed")
        return m

def make_manifest(inputs,tokenizer_python):
    texts={k:r["instructions"]+"\n"+r["input"] for k,r in inputs.requests.items()}
    counts=own.reference_counts(tokenizer_python,texts)
    arms={}
    for slot,e in inputs.entries.items():
        row=counts["counts"][slot]
        measured={k:row[k] for k in counts["encoding_sha256"]}
        need(all(0<v<=d.INPUT_CAP for v in measured.values()),"Local count cap")
        arms[slot]=e|{"local_render_sha256":row["sha256"],"local_reference_tokens":measured,
                      "provider_input_count":None}
    return {"protocol_id":PROTOCOL,"status":"PROPOSED_NOT_APPROVED",
            "cohort_sha256":PIN,"model":p.MODEL,"order":list(inputs.order),"arms":arms,
            "input_cap":d.INPUT_CAP,"output_cap":d.OUTPUT_CAP,"attempts_per_slot":1,
            "retries":0,"concurrency":1,"feedback_rounds":0,
            "cache_policy":live.CACHE_POLICY,"rates_per_million":{"input":str(p.INPUT_RATE),
              "output":str(p.OUTPUT_RATE),"read":str(live.CACHE_READ_RATE),
              "write_30m":str(live.CACHE_WRITE_RATE),"count_contingency":str(live.COUNT_ALLOWANCE_RATE)},
            "reserve_micro_per_slot":RESERVE,"total_reserve_micro":9*RESERVE,"cap_micro":CAP,
            "approved":False,"approved_spend_usd":"0","provider_calls":0,
            "official_tasks_scored":0,"candidate_execution_authorized":False,
            "reference_tokenizer":{k:v for k,v in counts.items() if k!="counts"},
            "frozen_original_plan_changed":False}

def local_root():
    base=Path(os.environ.get("LOCALAPPDATA",""))
    need(base.is_absolute() and base.is_dir() and live._ordinary(base),"Unsafe local appdata")
    path=base/DIRECTORY
    need(not path.is_symlink() and (not path.exists() or (path.is_dir() and live._ordinary(path))) and
         not path.resolve().is_relative_to(ROOT.resolve()),"Unsafe private run path")
    return path

def approval(root,sha,inputs):
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"Approval absent")
    raw=path.read_bytes()
    need(type(sha) is str and digest(raw)==sha,"Approval hash mismatch")
    a=loads(raw)
    exact={"protocol_id":PROTOCOL,"manifest_sha256":PROPOSAL_SHA,"cohort_sha256":PIN,
           "model":p.MODEL,"max_token_cost_usd":"0.075","approved_scope":"OWN_CRUD_NINE_SLOT_COLLECTION_ONLY",
           "cache_policy":live.CACHE_POLICY,"authorize_collection":True,
           "authorize_own_source_transfer":True,"count_endpoint_cost_reviewed":True,
           "non_token_costs_reviewed":True,"authorize_candidate_execution":False}
    extra={"operator","approved_at_utc","expires_at_utc","organization","project"}
    need(type(a) is dict and set(a)==set(exact)|extra and all(type(a[k]) is type(v) and a[k]==v for k,v in exact.items()),
         "Approval scope mismatch")
    need(type(a["operator"]) is str and 0<len(a["operator"].strip())<=100,"Operator required")
    start,end=live._date(a["approved_at_utc"]),live._date(a["expires_at_utc"])
    need(start<=datetime.now(timezone.utc)<end and end-start<=timedelta(hours=24),"Approval expired")
    cfg=live.configured_credentials()
    need(all(a[k]==cfg[k] for k in ("organization","project")),"Credential routing mismatch")
    inputs.verify()
    return a

class Ledger(d.Ledger):
    cap_micro=CAP
    reserve_micro=RESERVE
    manifest_sha=PROPOSAL_SHA
    def __init__(self,root,inputs,sha):
        need(root==local_root() and root.is_dir() and live._ordinary(root),"Fixed private run required")
        self.root=root;self.inputs=inputs;self.approval_sha=sha
        self.approval=approval(root,sha,inputs);self.order=inputs.order
        self._wire_consumed=set()
        path=root/"collection.sqlite3"
        need(not path.exists() or live._ordinary(path),"Unsafe DB")
        super().__init__(path,inputs)

    def _frozen_requests(self,bundle):
        return bundle.requests,bundle.verify()

    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":PROPOSAL_SHA,"approval_sha256":self.approval_sha,
                         "cap_micro":CAP,"reserve_micro":RESERVE,"cache_policy":live.CACHE_POLICY})

    def recheck(self):
        need(approval(self.root,self.approval_sha,self.inputs)==self.approval,"Approval changed")

    def claim(self,arm,stage):
        self.recheck()
        super().claim(arm,stage)

    def consume_wire(self,arm,stage):
        need(arm in self.order and stage in ("COUNT","GENERATION"),"Unknown slot/stage")
        with self._tx() as (c,_):
            self._claimed(c,arm,stage)
            need((arm,stage) not in self._wire_consumed,"Wire already consumed")
            self._wire_consumed.add((arm,stage))

    def _validate(self,c):
        rows=super()._validate(c)
        need(sum(r["held_micro"]+r["accounted_micro"] for r in rows)<=CAP,"Budget exceeded")
        seen=[]
        pending_seen=False
        for r in rows:
            slot=r["arm"]
            terminal=r["state"] in d.TERMINAL
            if pending_seen:need(r["state"]=="RESERVED_UNSENT","Out-of-order ledger")
            if not terminal:pending_seen=True
            if r["state"] not in ("RESERVED_UNSENT","COUNT_IN_FLIGHT","UNKNOWN_COUNT"):
                art=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
                need(art is not None,"Count missing")
                count=loads(art["body"])
                need(count.get("object")=="response.input_tokens" and type(count.get("input_tokens")) is int and
                     count["input_tokens"]==r["count"] and 0<r["count"]<=d.INPUT_CAP,"Count mismatch")
            if terminal:
                art=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
                rec=self._price(slot,r["count"],art["body"],seen)
                need(rec==json.loads(r["receipt"]) and rec["response_id_sha256"]==r["response_sha"] and
                     rec["status"]==r["state"] and rec["estimated_total_with_count_contingency_micro_usd"]==r["accounted_micro"],
                     "Settled receipt changed")
                seen.append(r["response_sha"])
        need(c.execute("SELECT COUNT(*) FROM evaluation_artifacts").fetchone()[0]==0,"Collection only")
        return rows

    def _price(self,slot,count,body,prior):
        return live.priced_receipt(self.inputs.bundles[slot],self.inputs.entries[slot]["arm"],count,body,
                                  prior,source=self.inputs.sources[slot])

    settle_count=live.LiveLedger.settle_count

    def settle_generation(self,arm,body):
        need(type(body) is bytes and 0<len(body)<=d.MAX_RESPONSE_BYTES,"Bounded response required")
        with self._tx() as (c,rows):
            r=self._claimed(c,arm,"GENERATION")
            try:
                rec=self._price(arm,r["count"],body,[x["response_sha"] for x in rows if x["response_sha"]])
                state=rec["status"];rh=rec["response_id_sha256"]
                charge=rec["estimated_total_with_count_contingency_micro_usd"];held=0
            except (ValueError,RuntimeError,KeyError,TypeError,AttributeError,RecursionError):
                rec={"status":"UNKNOWN_USAGE_HOLD_FULL_RESERVE","usage":None}
                state="UNKNOWN_GENERATION";rh=None;charge=0;held=RESERVE
            c.execute("INSERT INTO response_artifacts VALUES(?,?,?,?)",(arm,body,digest(body),r["request_sha"]))
            c.execute("UPDATE slots SET state=?,response_sha=?,receipt=?,held_micro=?,accounted_micro=?,claim_sha=NULL WHERE arm=?",
                      (state,rh,d.render(rec),held,charge,arm))
        self._claims.pop((arm,"GENERATION"),None)
        return state in d.TERMINAL

    def snapshot(self):
        s=super().snapshot()
        s["mode"]=MODE;s["approval_sha256"]=self.approval_sha
        s["approved_spend_usd"]="0.075"
        s["reserved_estimated_micro_usd"]=s.pop("held_hypothetical_micro_usd")
        s["accounted_with_count_contingency_micro_usd"]=s.pop("accounted_hypothetical_micro_usd")
        s["potential_generation_attempts"]=sum(r["state"] in ("GENERATION_IN_FLIGHT","UNKNOWN_GENERATION")+d.TERMINAL for r in s["rows"])
        for k in ("real_provider_calls","model_launch_allowed"):s.pop(k)
        s["provider_invoice_reconciled"]=False
        s["candidate_execution_authorized"]=False
        return s

class Transport(live.LiveTransport):
    def _require_ledger(self,ledger):
        need(type(ledger) is Ledger,"Approved CRUD ledger required")

def collect_next(ledger,tr):
    need(type(ledger) is Ledger and type(tr) is Transport and tr.ledger is ledger,"Transport binding")
    s=ledger.snapshot()
    if s["blocked"]:return s
    row=next((r for r in s["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return s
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
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tokenizer-python")
    ap.add_argument("--write-proposal",action="store_true")
    ap.add_argument("--collect",action="store_true")
    ap.add_argument("--approval-sha256")
    args=ap.parse_args()
    with TemporaryDirectory(prefix="own-crud-inputs-") as t:
        inputs=Inputs(Path(t))
        if args.write_proposal:
            need(not args.collect and args.tokenizer_python,"Offline proposal generation only")
            raw=(json.dumps(make_manifest(inputs,args.tokenizer_python),sort_keys=True,indent=2)+"\n").encode()
            with PROPOSAL.open("xb") as f:f.write(raw)
            print("PROPOSAL_SHA256",digest(raw));return 0
        m=inputs.verify()
        root=local_root()
        if not args.collect:
            import openai,httpx
            try:live.configured_credentials();configured=True
            except (ValueError,OSError,RuntimeError):configured=False
            print(json.dumps({"status":"LOCAL_PREFLIGHT_ONLY","slots":len(inputs.order),
                "proposal_sha256":PROPOSAL_SHA,"model":p.MODEL,
                "existing_credentials_configured":configured,"approval_present":(root/"approval.json").is_file(),
                "live_db_present":(root/"collection.sqlite3").exists(),
                "sdk_verified":openai.__version__==d.SDK_VERSION and httpx.__version__==d.HTTPX_VERSION,
                "reserve_micro":m["total_reserve_micro"],"cap_micro":CAP,
                "provider_calls":0,"candidate_execution_authorized":False},sort_keys=True))
            return 0
        need(args.approval_sha256 is not None,"Explicit approval SHA required")
        ledger=Ledger(root,inputs,args.approval_sha256)
        tr=Transport(ledger)
        try:
            s=collect_next(ledger,tr)
            print(json.dumps(s,sort_keys=True,indent=2))
            return 2 if s["blocked"] else 0
        finally:tr.close()

if __name__=="__main__":
    try:raise SystemExit(main())
    except (ValueError,RuntimeError,OSError) as exc:
        print(json.dumps({"status":"BLOCKED_LOCAL_ADMISSION","error_type":type(exc).__name__}))
        raise SystemExit(2)
