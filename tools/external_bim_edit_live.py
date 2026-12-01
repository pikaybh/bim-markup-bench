"""Single external source / three-arm collection, gated by new explicit approval.
Uses the existing durable ledger and guarded SDK transport; no evaluation.
"""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from decimal import Decimal
import argparse,json,os,re,sqlite3
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_live_collection as live
from src.runner import own_crud_live_collection as crud
from src.runner import own_pilot_protocol_candidate as p
from src.runner.one_shot_text_transport import need,digest
from tools import reference_transport_admission as a
from tools import external_bim_edit_smoke as s

PIN="e1263588796d227dbc9edfe1d0936f101bda97d873a1675ce2c55e03d23a8994"
MODE="EXTERNAL_BIM_EDIT_SMOKE_COLLECTION_V1"
DIRECTORY="bim-markup-bench-external-bim-edit-smoke-v1"
RATES={"input":"0.10","output":"0.50","cached":"0.01","write_30m":"0.125","count_contingency":"0.10"}

def frozen(inputs):
    raw=s.MANIFEST.read_bytes()
    need(digest(raw)==PIN,"Manifest drift")
    m=inputs.verify(crud.loads(raw))
    need(m["rates_per_million"]==RATES and
         RATES=={"input":str(p.INPUT_RATE),"output":str(p.OUTPUT_RATE),
                 "cached":str(live.CACHE_READ_RATE),"write_30m":str(live.CACHE_WRITE_RATE),
                 "count_contingency":str(live.COUNT_ALLOWANCE_RATE)}
         and s.RESERVE_MICRO==39000 and 3*s.RESERVE_MICRO<=s.CAP_MICRO,
         "Unreviewed pricing")
    return m

def local_root():
    raw=os.environ.get("LOCALAPPDATA","");base=Path(raw)
    need(bool(raw) and base.is_absolute() and base.is_dir() and live._ordinary(base),"Private root unavailable")
    root=base/DIRECTORY
    need(not root.is_symlink() and not root.resolve().is_relative_to(s.ROOT.resolve())
         and (not root.exists() or (root.is_dir() and live._ordinary(root))),"Unsafe private root")
    return root

def approval(root,sha,inputs):
    m=frozen(inputs)
    need(root==local_root() and root.is_dir(),"Fixed run directory required")
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"New approval absent")
    raw=path.read_bytes()
    need(type(sha) is str and digest(raw)==sha,"Approval hash mismatch")
    obj=crud.loads(raw)
    exact={"protocol_id":s.PROTOCOL,"manifest_sha256":PIN,"task_id":s.TASK,
           "source_sha256":s.SOURCE_SHA,"shared_sha256":m["shared_sha256"],"model":p.MODEL,
           "approved_scope":"ONE_PUBLIC_BIM_EDIT_TASK_THREE_ARM_COLLECTION_ONLY",
           "max_token_cost_usd":"0.15","rates_per_million":RATES,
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

def priced_receipt(inputs,arm,count,body,prior=(),*,input_cap=s.INPUT_CAP,output_cap=s.OUTPUT_CAP,reserve_micro=s.RESERVE_MICRO,source_sha=s.SOURCE_SHA):
    need(type(body) is bytes and 0<len(body)<=d.MAX_RESPONSE_BYTES,"Bounded response required")
    data=crud.loads(body)
    need(type(data) is dict and data.get("object")=="response" and
         data.get("service_tier")=="default" and data.get("model")==p.MODEL,"Receipt identity")
    rid=data.get("id")
    need(type(rid) is str and re.fullmatch(r"resp_[A-Za-z0-9_-]{1,128}",rid),"Invalid response ID")
    rh=digest(rid.encode());need(rh not in prior,"Duplicate response ID")
    u=data["usage"];inp=u["input_tokens_details"];out=u["output_tokens_details"]
    i,o,total=u["input_tokens"],u["output_tokens"],u["total_tokens"]
    cached,reasoning=inp["cached_tokens"],out["reasoning_tokens"]
    need(all(type(v) is int and v>=0 for v in (i,o,total,cached,reasoning)) and
         type(count) is int and 0<count==i<=input_cap and o<=output_cap and
         total==i+o and cached<=i and reasoning<=o,"Invalid usage/count")
    need(set(inp)<={"cached_tokens","cache_write_tokens","cache_write_tokens_details"} and
         set(out)=={"reasoning_tokens"},"Unknown billed category")
    written=inp.get("cache_write_tokens",0);details=inp.get("cache_write_tokens_details")
    if details is None:
        need(type(written) is int and written==0,"Missing TTL");w30=w12=0
    else:
        need(type(details) is dict and set(details)=={"ttl_30m_tokens","ttl_12h_tokens"},"Unknown TTL")
        w30,w12=details["ttl_30m_tokens"],details["ttl_12h_tokens"]
    need(all(type(v) is int and v>=0 for v in (written,w30,w12)) and
         w12==0 and w30==written and cached+written<=i,"Unpriced or inconsistent cache")
    cost=(Decimal(i-cached-written)*p.INPUT_RATE+Decimal(cached)*live.CACHE_READ_RATE+
          Decimal(w30)*live.CACHE_WRITE_RATE+Decimal(o)*p.OUTPUT_RATE)/1000000
    allowance=Decimal(count)*live.COUNT_ALLOWANCE_RATE/1000000
    charge=live._micro(cost+allowance);need(charge<=reserve_micro,"Reserve exceeded")
    rec={"status":d.TERMINAL[1],"preflight_input_count":count,"response_id_sha256":rh,
         "usage":{"input_tokens":i,"output_tokens":o,"total_tokens":total,
                  "cached_tokens":cached,"reasoning_tokens":reasoning},
         "cache_pricing_policy":live.CACHE_POLICY,"cache_write_tokens":written,
         "cache_write_30m_tokens":w30,"cache_write_12h_tokens":w12,"uncached_input_tokens":i-cached-written,
         "estimated_generation_cost_usd":str(cost),"count_request_contingency_usd":str(allowance),
         "estimated_total_with_count_contingency_micro_usd":charge}
    if data.get("status")!="completed":
        rec["status"]=d.TERMINAL[2];return rec
    base=inputs.bundle.base(arm)
    session=a.native_session("exact") if arm=="I_NATIVE" else a.FactorialDocument(
        arm,inputs.source,source_sha=source_sha,transport="exact")
    need(arm=="I_NATIVE" and base==b"" or arm!="I_NATIVE" and session.base==base,"Original base drift")
    try:
        items=data["output"];need(type(items) is list,"Output missing")
        msgs=[]
        for x in items:
            need(type(x) is dict,"Malformed output")
            if x.get("type")=="reasoning":continue
            need(x.get("type")=="message" and x.get("role")=="assistant" and x.get("status")=="completed","Unexpected output item")
            msgs.append(x)
        need(len(msgs)==1,"One message required")
        content=msgs[0]["content"]
        need(type(content) is list and len(content)==1 and content[0].get("type")=="output_text"
             and type(content[0].get("text")) is str,"Text required")
        raw=content[0]["text"].encode("utf8","strict")
        rec.update(submission_sha256=digest(raw),submission_bytes=len(raw))
        if arm=="D_FULL":
            env=crud.loads(raw)
            visible=inputs.views["full.xml"].decode("utf8")
            need(all(type(h["old"]) is str and h["old"] and h["old"] in visible and
                     "WITHHELD metadata" not in h["old"] and "WITHHELD metadata" not in h["new"]
                     for h in env["edits"]),"Anchor includes withheld record")
        accepted=session.submit(raw)
        if arm=="D_FULL":s.protected_graph_unchanged(base,accepted.final_bytes,inputs.protected_ids)
    except (ValueError,UnicodeError,KeyError,TypeError,AttributeError,RecursionError):
        return rec
    need(accepted.submission_sha256==digest(raw) and accepted.base_sha256==digest(base),"Admission drift")
    rec.update(status=d.TERMINAL[0],final_sha256=accepted.final_sha256)
    return rec

class Ledger(d.Ledger):
    order=s.ORDER;cap_micro=s.CAP_MICRO;reserve_micro=s.RESERVE_MICRO;manifest_sha=PIN
    input_cap=s.INPUT_CAP
    def __init__(self,root,inputs,sha):
        self.root=root;self.inputs=inputs;self.approval_sha=sha
        self.approval=approval(root,sha,inputs)
        self._wire_consumed=set();self._receipt_cache={}
        self.marker=root/"run-claimed.json";self.db=root/"collection.sqlite3"
        self.marker_bytes=d.render({"mode":MODE,"manifest_sha256":PIN,"approval_sha256":sha}).encode()
        self._safe_paths()
        self._initializing=not self.marker.exists()
        if self._initializing:
            need(not self.db.exists(),"Unclaimed database")
            with self.marker.open("xb") as h:
                h.write(self.marker_bytes);h.flush();os.fsync(h.fileno())
        else:need(self.db.is_file(),"Claimed database missing; no restart")
        try:super().__init__(self.db,inputs)
        finally:self._initializing=False
    def _safe_paths(self):
        need(self.root==local_root() and self.root.is_dir() and live._ordinary(self.root),"Unsafe root")
        for path in (self.marker,self.db,Path(str(self.db)+"-wal"),Path(str(self.db)+"-shm"),Path(str(self.db)+"-journal")):
            need(not path.is_symlink() and (not path.exists() or (path.is_file() and live._ordinary(path))),"Unsafe artifact")
    def _check_marker(self):
        self._safe_paths()
        need(self.marker.is_file() and self.marker.read_bytes()==self.marker_bytes,"Run claim mismatch")
    def _connect(self):
        self._check_marker()
        if self._initializing:return super()._connect()
        need(self.db.is_file(),"Claimed database missing")
        c=None
        try:
            c=sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,isolation_level=None,timeout=10)
            c.row_factory=sqlite3.Row
            row=c.execute("SELECT body FROM policy WHERE id=1").fetchone()
            need(row is not None and row[0]==self._policy_body(),"Claimed policy missing")
            need(c.execute("SELECT COUNT(*) FROM slots").fetchone()[0]==len(self.order),"Claimed roster missing")
            c.execute("PRAGMA busy_timeout=10000");c.execute("PRAGMA journal_mode=WAL");c.execute("PRAGMA synchronous=FULL")
            return c
        except sqlite3.Error:
            if c is not None:c.close()
            need(False,"Claimed database unreadable; no restart")
        except BaseException:
            if c is not None:c.close()
            raise
    def _frozen_requests(self,inputs):return inputs.requests,frozen(inputs)
    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":PIN,"approval_sha256":self.approval_sha,
                         "cap_micro":s.CAP_MICRO,"reserve_micro":s.RESERVE_MICRO,"rates_per_million":RATES,
                         "cache_policy":live.CACHE_POLICY})
    def recheck(self):
        self._check_marker()
        need(self.db.is_file() and approval(self.root,self.approval_sha,self.inputs)==self.approval,"Approval or run changed")
    def claim(self,arm,stage):
        self.recheck();super().claim(arm,stage)
    def consume_wire(self,arm,stage):
        self.recheck();crud.Ledger.consume_wire(self,arm,stage)
    def _price(self,arm,count,body,prior):
        key=(arm,count,digest(body))
        if key not in self._receipt_cache:self._receipt_cache[key]=priced_receipt(self.inputs,arm,count,body)
        rec=self._receipt_cache[key]
        need(rec["response_id_sha256"] not in prior,"Duplicate response ID")
        return rec
    def _validate(self,c):
        rows=super()._validate(c)
        need(sum(r["held_micro"]+r["accounted_micro"] for r in rows)<=self.cap_micro,"Budget exceeded")
        pending=False;seen=[]
        for r in rows:
            arm=r["arm"];state=r["state"];terminal=state in d.TERMINAL
            if pending:need(state=="RESERVED_UNSENT","Out-of-order ledger")
            if not terminal:pending=True
            need((r["claim_sha"] is not None)==(state in d.PENDING),"Claim/state mismatch")
            if state=="RESERVED_UNSENT":
                need(r["count"] is None and r["receipt"] is None and r["response_sha"] is None,"Unexpected unsent receipt")
            if state not in ("RESERVED_UNSENT","COUNT_IN_FLIGHT","UNKNOWN_COUNT"):
                art=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(arm,)).fetchone()
                need(art is not None,"Count missing")
                count=crud.loads(art["body"])
                need(count.get("object")=="response.input_tokens" and type(count.get("input_tokens")) is int and
                     count["input_tokens"]==r["count"] and 0<r["count"]<=self.input_cap,"Count mismatch")
            if terminal:
                art=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(arm,)).fetchone()
                rec=self._price(arm,r["count"],art["body"],seen)
                need(rec==json.loads(r["receipt"]) and rec["response_id_sha256"]==r["response_sha"] and
                     rec["status"]==state and rec["estimated_total_with_count_contingency_micro_usd"]==r["accounted_micro"] and
                     r["held_micro"]==0,"Settled receipt drift")
                seen.append(r["response_sha"])
            else:need(r["held_micro"]==self.reserve_micro and r["accounted_micro"]==0,"Unsettled reserve drift")
        need(c.execute("SELECT COUNT(*) FROM evaluation_artifacts").fetchone()[0]==0,"Collection only")
        return rows
    def settle_count(self,arm,raw):
        need(type(raw) is bytes and 0<len(raw)<=d.MAX_RESPONSE_BYTES,"Bounded count body")
        try:
            obj=crud.loads(raw)
            n=obj.get("input_tokens") if type(obj) is dict and obj.get("object")=="response.input_tokens" else None
        except (ValueError,UnicodeError,RecursionError):n=None
        ok=type(n) is int and 0<n<=self.input_cap
        with self._tx() as (c,_):
            r=self._claimed(c,arm,"COUNT")
            c.execute("INSERT INTO count_artifacts VALUES(?,?,?,?)",(arm,raw,digest(raw),r["count_sha"]))
            c.execute("UPDATE slots SET state=?,count=?,claim_sha=NULL WHERE arm=?",
                      ("COUNT_READY" if ok else "UNKNOWN_COUNT",n if ok else None,arm))
        self._claims.pop((arm,"COUNT"),None);return ok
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
                state="UNKNOWN_GENERATION";rh=None;charge=0;held=self.reserve_micro
            c.execute("INSERT INTO response_artifacts VALUES(?,?,?,?)",(arm,body,digest(body),r["request_sha"]))
            c.execute("UPDATE slots SET state=?,response_sha=?,receipt=?,held_micro=?,accounted_micro=?,claim_sha=NULL WHERE arm=?",
                      (state,rh,d.render(rec),held,charge,arm))
        self._claims.pop((arm,"GENERATION"),None);return state in d.TERMINAL
    def snapshot(self):
        frozen(self.inputs)
        q=super().snapshot();q["mode"]=MODE;q["approval_sha256"]=self.approval_sha
        q["approved_spend_usd"]="0.15"
        q["reserved_estimated_micro_usd"]=q.pop("held_hypothetical_micro_usd")
        q["accounted_with_count_contingency_micro_usd"]=q.pop("accounted_hypothetical_micro_usd")
        q.pop("real_provider_calls");q.pop("model_launch_allowed")
        q["provider_invoice_reconciled"]=False
        return q

class Transport(live.LiveTransport):
    def _require_ledger(self,ledger):need(type(ledger) is Ledger,"Approved external ledger required")

def collect_next(ledger,tr):
    need(type(ledger) is Ledger and type(tr) is Transport and tr.ledger is ledger,"Transport binding")
    snapshot=ledger.snapshot()
    if snapshot["blocked"]:return snapshot
    row=next((r for r in snapshot["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return snapshot
    arm=row["arm"]
    if row["state"]=="RESERVED_UNSENT":
        ledger.claim(arm,"COUNT")
        try:raw=tr.send(arm,"COUNT")
        except Exception:
            ledger.unknown(arm,"COUNT");return ledger.snapshot()
        if not ledger.settle_count(arm,raw):return ledger.snapshot()
    ledger.claim(arm,"GENERATION")
    try:raw=tr.send(arm,"GENERATION")
    except Exception:
        ledger.unknown(arm,"GENERATION");return ledger.snapshot()
    ledger.settle_generation(arm,raw)
    return ledger.snapshot()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--collect",action="store_true")
    ap.add_argument("--approval-sha256");args=ap.parse_args()
    inputs=s.Inputs();frozen(inputs);root=local_root()
    if not args.collect:
        import openai,httpx
        try:live.configured_credentials();cfg=True
        except (ValueError,OSError,RuntimeError):cfg=False
        print(json.dumps({"status":"LOCAL_PREFLIGHT_ONLY","manifest_sha256":PIN,"slots":3,"model":p.MODEL,
                          "approval_present":(root/"approval.json").is_file(),"configured_credentials_present":cfg,
                          "sdk_verified":openai.__version__==d.SDK_VERSION and httpx.__version__==d.HTTPX_VERSION,
                          "reserve_micro":3*s.RESERVE_MICRO,"cap_micro":s.CAP_MICRO,
                          "actual_provider_calls":0,"candidate_execution_authorized":False},sort_keys=True))
        return 0
    need(args.approval_sha256 is not None,"New approval required")
    ledger=Ledger(root,inputs,args.approval_sha256);tr=Transport(ledger)
    try:
        for _ in range(3):
            snapshot=collect_next(ledger,tr)
            print(json.dumps({"states":[r["state"] for r in snapshot["rows"]],
                  "accounted_micro":snapshot["accounted_with_count_contingency_micro_usd"],
                  "reserve_micro":snapshot["reserved_estimated_micro_usd"],"blocked":snapshot["blocked"]}),flush=True)
            if snapshot["blocked"] or all(r["state"] in d.TERMINAL for r in snapshot["rows"]):break
        return 2 if snapshot["blocked"] else 0
    finally:tr.close()
if __name__=="__main__":
    try:raise SystemExit(main())
    except (ValueError,RuntimeError,OSError) as exc:
        print(json.dumps({"status":"BLOCKED_LOCAL_ADMISSION","error_type":type(exc).__name__}))
        raise SystemExit(2)
