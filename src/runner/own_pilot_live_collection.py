"""Operator-approved, fixed OWN pilot collection only (no candidate execution).

Default command is a local preflight. No approved file is shipped. Explicit
external operator approval is required even for the token-count request.
One fixed local run directory per frozen proposal, separate from mock DBs.
This is a model-token estimate controller, not an account-wide billing cap.
"""
from __future__ import annotations
from datetime import datetime,timezone,timedelta
from decimal import Decimal,ROUND_CEILING
import argparse
import json
import os
from pathlib import Path
import re
import stat

from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import need,digest,_pairs,_constant

LIVE_MODE="OWN_APPROVED_LUNA_COLLECTION_V2"
API="https://api.openai.com/v1"
DIRECTORY="bim-markup-bench-own-pilot-luna-v2"
APPROVAL_FIELDS={"protocol_id","manifest_sha256","source_sha256","model","max_token_cost_usd",
                 "input_usd_per_million","output_usd_per_million","approved_scope",
                 "operator","approved_at_utc","expires_at_utc","organization","project",
                 "count_endpoint_cost_reviewed","non_token_costs_reviewed",
                 "authorize_own_source_transfer","authorize_collection",
                 "authorize_candidate_execution"}


def _ordinary(pth):
    """Reject symlinks/junctions/reparse points on Windows and symlinks elsewhere."""
    st=pth.lstat()
    return not stat.S_ISLNK(st.st_mode) and not (
        getattr(st,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024))


def local_root():
    value=os.environ.get("LOCALAPPDATA","")
    base=Path(value)
    need(bool(value) and base.is_absolute() and base.is_dir() and _ordinary(base),
         "Trusted LOCALAPPDATA required")
    path=base/DIRECTORY
    need(not path.is_symlink() and (not path.exists() or (path.is_dir() and _ordinary(path))),
         "Unsafe private pilot directory")
    # Never put response bodies or operator approvals in the checkout.
    need(not path.resolve().is_relative_to(own.ROOT.resolve()),"Pilot storage must be outside checkout")
    return path


def _credential_path():
    return own.ROOT/".env"


def configured_credentials():
    """The existing Git-ignored repository .env is authoritative.

    Never print the values or load arbitrary endpoint/proxy configuration.
    Optional organization/project headers may be absent, as in the original
    working P0 configuration. Conflicting environment settings fail closed.
    """
    from dotenv import dotenv_values
    path=_credential_path()
    need(path.is_file() and _ordinary(path) and 0<path.stat().st_size<=65536,
         "Existing repository .env missing or unsafe")
    cfg=dotenv_values(path,interpolate=False)
    model=cfg.get("OPENAI_MODEL")
    key=cfg.get("OPENAI_API_KEY")
    need(model==p.MODEL and type(key) is str and bool(key.strip()),
         "Existing configured model or credential mismatch")
    need(os.environ.get("OPENAI_MODEL",model)==model,
         "Process model differs from repository configuration")
    need(not cfg.get("OPENAI_BASE_URL") or cfg["OPENAI_BASE_URL"].rstrip("/")==API,
         "Unexpected configured API endpoint")
    org=cfg.get("OPENAI_ORG_ID") or cfg.get("OPENAI_ORGANIZATION") or None
    project=cfg.get("OPENAI_PROJECT_ID") or cfg.get("OPENAI_PROJECT") or None
    for name,wanted in (("OPENAI_ORG_ID",org),("OPENAI_PROJECT_ID",project)):
        need(not os.environ.get(name) or os.environ[name]==wanted,
             "Process organization/project differs from repository configuration")
    return {"model":model,"api_key":key,"organization":org,"project":project}


# Post-dispatch accounting-only correction. Frozen model requests stay exact.
# 30-minute caching is the documented default; 12h or unknown prices halt.
CACHE_WRITE_RATE=Decimal("0.125")
CACHE_READ_RATE=Decimal("0.01")
COUNT_ALLOWANCE_RATE=Decimal("0.10")
CACHE_RESERVE_MICRO=7500  # 20k*0.125 + 6k*0.50 + 20k*0.10, in micro-USD
CACHE_POLICY="LUNA_DEFAULT_30M_CACHE_PLUS_COUNT_CONTINGENCY_V1"


def _micro(amount):
    return int((amount*1000000).to_integral_value(rounding=ROUND_CEILING))


def priced_receipt(bundle,arm,count,body,prior_hashes=(),*,source=None):
    """Account exact observed receipt, never dispatch, repair or grade it."""
    need(type(body) is bytes and 0<len(body)<=d.MAX_RESPONSE_BYTES,"Bounded receipt required")
    data=json.loads(body.decode("utf8","strict"),object_pairs_hook=_pairs,
                    parse_int=d.response_integer,parse_constant=_constant)
    need(type(data) is dict and data.get("object")=="response" and
         data.get("service_tier")=="default","Unsupported receipt tier")
    replay=p.ReceiptReplay(bundle,source=source)
    replay.next=p.ORDER.index(arm)
    replay.admit(arm,count)
    row=replay.receive(arm,data)
    need(row["status"] in d.TERMINAL and row["response_id_sha256"] not in prior_hashes,
         "Uncertain, mismatched or duplicate usage")
    u=data["usage"]
    inp=u["input_tokens_details"];out=u["output_tokens_details"]
    need(set(inp)<= {"cached_tokens","cache_write_tokens","cache_write_tokens_details"}
         and set(out)=={"reasoning_tokens"},"Unknown billed token category")
    written=inp.get("cache_write_tokens",0)
    details=inp.get("cache_write_tokens_details")
    if details is None:
        need(type(written) is int and written==0,"Missing cache write TTL")
        w30=w12=0
    else:
        need(type(details) is dict and set(details)=={"ttl_30m_tokens","ttl_12h_tokens"},
             "Unknown cache-write TTL category")
        w30,w12=details["ttl_30m_tokens"],details["ttl_12h_tokens"]
    i,o,cached=u["input_tokens"],u["output_tokens"],inp["cached_tokens"]
    need(all(type(v) is int and v>=0 for v in (written,w30,w12)) and
         w12==0 and w30==written and cached+written<=i,
         "Unpriced or inconsistent cache usage")
    amount=(Decimal(i-cached-written)*p.INPUT_RATE+Decimal(cached)*CACHE_READ_RATE+
            Decimal(w30)*CACHE_WRITE_RATE+Decimal(o)*p.OUTPUT_RATE)/1000000
    # No assertion that count endpoint bills at this rate; this is a
    # conservative contingency, not a second observed charge.
    count_allowance=Decimal(count)*COUNT_ALLOWANCE_RATE/1000000
    row.update(cache_pricing_policy=CACHE_POLICY,cache_write_tokens=written,
               cache_write_30m_tokens=w30,cache_write_12h_tokens=w12,
               uncached_input_tokens=i-cached-written,
               estimated_generation_cost_usd=str(amount),
               count_request_contingency_usd=str(count_allowance),
               estimated_total_with_count_contingency_micro_usd=_micro(amount+count_allowance))
    need(row["estimated_total_with_count_contingency_micro_usd"]<=CACHE_RESERVE_MICRO,
         "Cache-aware reserve exceeded")
    return row


def _date(text):
    need(type(text) is str and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ",text),
         "UTC timestamp required")
    return datetime.fromisoformat(text.replace("Z","+00:00"))


def approval(root,sha,bundle,*,now=None):
    path=root/"approval.json"
    need(path.is_file() and _ordinary(path) and 0<path.stat().st_size<=8192,
         "Explicit operator approval file absent")
    raw=path.read_bytes()
    need(type(sha) is str and re.fullmatch("[0-9a-f]{64}",sha) and digest(raw)==sha,
         "Operator approval SHA mismatch")
    obj=json.loads(raw.decode("utf8","strict"),object_pairs_hook=_pairs,
                   parse_int=d.response_integer,parse_constant=_constant)
    need(type(obj) is dict and set(obj)==APPROVAL_FIELDS,"Unexpected approval schema")
    exact={"protocol_id":p.PROTOCOL_ID,"manifest_sha256":d.MANIFEST_SHA,
           "source_sha256":bundle.source_sha,"model":p.MODEL,
           "max_token_cost_usd":str(p.PROPOSED_CAP),"input_usd_per_million":str(p.INPUT_RATE),
           "output_usd_per_million":str(p.OUTPUT_RATE),"approved_scope":"OWN_SYNTHETIC_THREE_ARM_COLLECTION_ONLY"}
    need(all(obj[k]==v for k,v in exact.items()),"Approval scope/model/price mismatch")
    need(all(obj[k] is True for k in ("authorize_own_source_transfer","authorize_collection",
               "count_endpoint_cost_reviewed","non_token_costs_reviewed")) and
         obj["authorize_candidate_execution"] is False,"Explicit collection-only consent required")
    need(type(obj["operator"]) is str and 0<len(obj["operator"].strip())<=100,
         "Named operator required")
    for field,prefix in (("organization","org-"),("project","proj_")):
        need(obj[field] is None or (type(obj[field]) is str and re.fullmatch(re.escape(prefix)+r"[A-Za-z0-9_-]{4,120}",obj[field])),
             "Configured organization/project or null required")
    cfg=configured_credentials()
    need(all(obj[k]==cfg[k] for k in ("organization","project")),
         "Approval routing differs from existing credentials")
    start,end=_date(obj["approved_at_utc"]),_date(obj["expires_at_utc"])
    current=now or datetime.now(timezone.utc)
    need(start<=current<end and end-start<=timedelta(hours=24),
         "Approval expired, future-dated, or validity exceeds 24 hours")
    return obj


class LiveLedger(d.Ledger):
    def __init__(self,root,bundle,sha):
        need(root==local_root() and root.is_dir() and _ordinary(root),"Fixed private run required")
        self.approval_sha=sha
        self.approval=approval(root,sha,bundle)
        self.root=root
        self._wire_consumed=set()
        path=root/"collection.sqlite3"
        need(not path.exists() or _ordinary(path),"Unsafe live ledger")
        super().__init__(path,bundle)

    def _policy_body(self):
        return d.render({"mode":LIVE_MODE,"manifest_sha256":d.MANIFEST_SHA,
                         "approval_sha256":self.approval_sha,"cap_micro":d.CAP_MICRO,
                         "reserve_micro":d.RESERVE_MICRO})

    def recheck(self):
        need(approval(self.root,self.approval_sha,self.bundle)==self.approval,
             "Operator authorization changed")
        d.frozen_requests(self.bundle)
        need(digest(own.OWN_SOURCE.read_bytes())==own.EXPECTED_OWN_SOURCE_SHA256,
             "OWN source drift")
        configured_credentials()

    def claim(self,arm,stage):
        self.recheck()
        super().claim(arm,stage)

    def consume_wire(self,arm,stage):
        need(arm in p.ORDER and stage in ("COUNT","GENERATION"),"Invalid dispatch stage")
        with self._tx() as (c,_):
            self._claimed(c,arm,stage)
            need((arm,stage) not in self._wire_consumed,"Wire attempt already consumed")
            self._wire_consumed.add((arm,stage))

    def _validate(self,c):
        rows=super()._validate(c)
        for r in rows:
            if r["state"] not in ("RESERVED_UNSENT","COUNT_IN_FLIGHT","UNKNOWN_COUNT"):
                art=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(r["arm"],)).fetchone()
                need(art is not None,"Live count artifact missing")
                data=json.loads(art["body"].decode("utf8","strict"),object_pairs_hook=_pairs,
                                parse_int=d.response_integer,parse_constant=_constant)
                need(type(data) is dict and data.get("object")=="response.input_tokens"
                     and type(data.get("input_tokens")) is int and data["input_tokens"]==r["count"]
                     and 0<r["count"]<=d.INPUT_CAP,"Live count artifact mismatch")
        return rows

    def settle_count(self,arm,raw):
        need(type(raw) is bytes and 0<len(raw)<=d.MAX_RESPONSE_BYTES,"Bounded count body required")
        try:
            data=json.loads(raw.decode("utf8","strict"),object_pairs_hook=_pairs,
                            parse_int=d.response_integer,parse_constant=_constant)
            count=data.get("input_tokens") if type(data) is dict and data.get("object")=="response.input_tokens" else None
        except (ValueError,UnicodeError,RecursionError):
            count=None
        valid=type(count) is int and 0<count<=d.INPUT_CAP
        with self._tx() as (c,_):
            row=self._claimed(c,arm,"COUNT")
            c.execute("INSERT INTO count_artifacts VALUES(?,?,?,?)",
                      (arm,raw,digest(raw),row["count_sha"]))
            c.execute("UPDATE slots SET state=?,count=?,claim_sha=NULL WHERE arm=?",
                      ("COUNT_READY" if valid else "UNKNOWN_COUNT",count if valid else None,arm))
        self._claims.pop((arm,"COUNT"),None)
        return valid

    @staticmethod
    def _cache_event(c):
        exists=c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cache_accounting_reconciliation'").fetchone()
        if not exists:return None
        row=c.execute("SELECT event FROM cache_accounting_reconciliation WHERE id=1").fetchone()
        need(row is not None,"Partial cache accounting event")
        return json.loads(row["event"])

    def reconcile_first_cache_receipt(self,expected_body_sha):
        """One reviewed reconciliation of the first *received* cache receipt.

        Never resend a request, never recover timeout/no-response/unknown
        usage, never unlock another arm. Preserve old state in the same
        transaction; reserve the remaining two slots before continuing.
        """
        self.recheck()
        with self._tx() as (c,rows):
            need(self._cache_event(c) is None,"Cache reconciliation already recorded")
            first=rows[0]
            need(first["arm"]==p.ORDER[0] and first["state"]=="UNKNOWN_GENERATION"
                 and first["claim_sha"] is None and first["response_sha"] is None
                 and all(r["state"]=="RESERVED_UNSENT" for r in rows[1:]),
                 "Only first fully received cache receipt can be reconciled")
            old=json.loads(first["receipt"])
            need(old["status"]=="UNKNOWN_USAGE_HOLD_FULL_RESERVE" and old["usage"] is None,
                 "Unexpected original rejection")
            art=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(first["arm"],)).fetchone()
            need(art is not None and art["body_sha"]==expected_body_sha,"Exact prior response SHA required")
            checked=priced_receipt(self.bundle,first["arm"],first["count"],art["body"])
            need(checked["cache_write_tokens"]>0,"Not the known cache-write incompatibility")
            charge=checked["estimated_total_with_count_contingency_micro_usd"]
            need(charge+2*CACHE_RESERVE_MICRO<=d.CAP_MICRO,"Remaining cache-aware reserve exceeds approval")
            event={"policy":CACHE_POLICY,"approval_sha256":self.approval_sha,
                   "source_response_body_sha256":art["body_sha"],"original_row":dict(first),
                   "original_slot_states":[r["state"] for r in rows],
                   "original_reserved_micro_usd":sum(r["held_micro"] for r in rows),
                   "new_receipt":checked,"remaining_slot_reserve_micro_usd":CACHE_RESERVE_MICRO,
                   "prices":{"input":"0.10","cached":"0.01","30m_write":"0.125","output":"0.50",
                             "count_contingency":"0.10"},
                   "price_reference":"https://developers.openai.com/api/docs/guides/prompt-caching",
                   "request_hashes_unchanged":True,"retries":0,"invoice_reconciled":False}
            c.execute("CREATE TABLE cache_accounting_reconciliation(id INTEGER PRIMARY KEY CHECK(id=1),event TEXT NOT NULL)")
            c.execute("INSERT INTO cache_accounting_reconciliation VALUES(1,?)",(d.render(event),))
            c.execute("UPDATE slots SET state=?,response_sha=?,receipt=?,held_micro=0,accounted_micro=? WHERE arm=?",
                      (checked["status"],checked["response_id_sha256"],d.render(checked),charge,first["arm"]))
            c.execute("UPDATE slots SET held_micro=? WHERE state='RESERVED_UNSENT'",(CACHE_RESERVE_MICRO,))
        return self.snapshot()

    def settle_generation(self,arm,body):
        with self._tx() as (c,_):
            active=self._cache_event(c) is not None
        if not active:return super().settle_generation(arm,body)
        need(type(body) is bytes and 0<len(body)<=d.MAX_RESPONSE_BYTES,"Bounded response required")
        with self._tx() as (c,rows):
            current=self._claimed(c,arm,"GENERATION")
            try:
                checked=priced_receipt(self.bundle,arm,current["count"],body,
                                      tuple(r["response_sha"] for r in rows if r["response_sha"]))
                charge=checked["estimated_total_with_count_contingency_micro_usd"]
                state=checked["status"];rh=checked["response_id_sha256"];held=0
            except (ValueError,KeyError,TypeError,AttributeError,RuntimeError):
                checked={"status":"UNKNOWN_USAGE_HOLD_FULL_RESERVE","usage":None,
                         "cache_pricing_policy":CACHE_POLICY}
                charge=0;state="UNKNOWN_GENERATION";rh=None;held=current["held_micro"]
            c.execute("INSERT INTO response_artifacts VALUES(?,?,?,?)",
                      (arm,body,digest(body),current["request_sha"]))
            c.execute("UPDATE slots SET state=?,response_sha=?,receipt=?,held_micro=?,accounted_micro=?,claim_sha=NULL WHERE arm=?",
                      (state,rh,d.render(checked),held,charge,arm))
        self._claims.pop((arm,"GENERATION"),None)
        return state in d.TERMINAL

    def snapshot(self):
        s=super().snapshot()
        s["mode"]=LIVE_MODE
        s["approval_sha256"]=self.approval_sha
        s["approved_spend_usd"]=str(p.PROPOSED_CAP)
        s["reserved_estimated_micro_usd"]=s.pop("held_hypothetical_micro_usd")
        s["reported_standard_token_estimate_micro_usd"]=s.pop("accounted_hypothetical_micro_usd")
        s.pop("real_provider_calls")
        s["potential_generation_attempts"]=sum(r["state"] in
           ("GENERATION_IN_FLIGHT","UNKNOWN_GENERATION")+d.TERMINAL for r in s["rows"])
        s["provider_invoice_reconciled"]=False
        s["candidate_execution_authorized"]=False
        s.pop("model_launch_allowed")
        s["collection_authorized_only"]=True
        with self._tx() as (c,rows):
            event=self._cache_event(c)
            if event:
                need(event["policy"]==CACHE_POLICY and event["approval_sha256"]==self.approval_sha,
                     "Cache reconciliation identity mismatch")
                first=rows[0]
                need(first["receipt"]==d.render(event["new_receipt"]) and first["state"] in d.TERMINAL,
                     "Reconciled first receipt changed")
                for r in rows:
                    if r["state"] in d.TERMINAL:
                        rec=json.loads(r["receipt"])
                        need(rec["cache_pricing_policy"]==CACHE_POLICY and
                             r["accounted_micro"]==rec["estimated_total_with_count_contingency_micro_usd"],
                             "Cache-priced ledger mismatch")
                    else:need(r["held_micro"]>=CACHE_RESERVE_MICRO,"Cache reserve missing")
                s["cache_accounting_reconciliation"]=event
                s["estimated_generation_cost_usd"]=str(sum((Decimal(json.loads(r["receipt"])["estimated_generation_cost_usd"])
                       for r in rows if r["state"] in d.TERMINAL),Decimal(0)))
                s["count_request_contingency_usd"]=str(sum((Decimal(json.loads(r["receipt"])["count_request_contingency_usd"])
                       for r in rows if r["state"] in d.TERMINAL),Decimal(0)))
                s["accounted_with_count_contingency_micro_usd"]=s.pop("reported_standard_token_estimate_micro_usd")
        return s


class LiveTransport:
    """Only real endpoint, no caller-supplied base URL, tools, retries or redirect.

    A wire guard verifies exact frozen body and one-use stage claim before the
    request is sent. No arbitrary request method is exported by the CLI.
    """
    def _require_ledger(self,ledger):
        need(type(ledger) is LiveLedger,"Approved live ledger required")

    def __init__(self,ledger):
        import openai,httpx
        self._require_ledger(ledger)
        ledger.recheck()
        need(openai.__version__==d.SDK_VERSION and httpx.__version__==d.HTTPX_VERSION,
             "SDK version not verified")
        self.ledger=ledger
        self.expected=None
        self.http=self._make_http_client(trust_env=False,follow_redirects=False,timeout=90,
                               event_hooks={"request":[self._guard]})
        self._credentials=configured_credentials()
        self.client=openai.OpenAI(api_key=self._credentials["api_key"],
            organization=ledger.approval["organization"],project=ledger.approval["project"],
            base_url=API,max_retries=0,timeout=90,http_client=self.http)
        # SDK treats an explicitly empty ambient env string as a header value.
        # Restore the resolved .env routing, including absent headers.
        self.client.organization=self._credentials["organization"]
        self.client.project=self._credentials["project"]

    @staticmethod
    def _make_http_client(**kwargs):
        import httpx
        return httpx.Client(**kwargs)

    def _guard(self,req):
        need(self.expected is not None,"No approved wire request")
        arm,stage,path,body=self.expected
        # Consume before send, including transport failure.
        self.expected=None
        self.ledger.recheck()
        need(configured_credentials()==self._credentials,"Credential changed after client initialization")
        with self.ledger._tx() as (c,_):
            self.ledger._claimed(c,arm,stage)
        need(req.method=="POST" and req.url.scheme=="https" and req.url.host=="api.openai.com"
             and req.url.port in (443,None) and req.url.path==path and not req.url.query
             and d.render(json.loads(req.content))==d.render(body),"Unexpected outbound request")
        need(req.headers.get("OpenAI-Organization")==self.ledger.approval["organization"]
             and req.headers.get("OpenAI-Project")==self.ledger.approval["project"],
             "Project/organization header mismatch")

    def send(self,arm,stage):
        self.ledger.consume_wire(arm,stage)
        req=self.ledger.requests[arm]
        if stage=="COUNT":
            body=p.count_request(req);path=d.COUNT_PATH
            method=self.client.responses.input_tokens.with_raw_response.count
        else:
            body=req;path=d.GEN_PATH
            method=self.client.responses.with_raw_response.create
        self.expected=(arm,stage,path,body)
        try:
            result=method(**body)
            need(self.expected is None,"Wire guard did not run")
            raw=result.http_response.content
            need(type(raw) is bytes and 0<len(raw)<=d.MAX_RESPONSE_BYTES,"Bounded response required")
            return raw
        finally:self.expected=None

    def close(self):self.client.close()


def collect_next(ledger,transport):
    need(type(ledger) is LiveLedger and type(transport) is LiveTransport and
         transport.ledger is ledger,"Live collection binding required")
    current=ledger.snapshot()
    if current["blocked"]:return current
    row=next((r for r in current["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return current
    arm=row["arm"]
    if row["state"]=="RESERVED_UNSENT":
        ledger.claim(arm,"COUNT")
        try:count=transport.send(arm,"COUNT")
        except Exception:
            ledger.unknown(arm,"COUNT")
            return ledger.snapshot()
        if not ledger.settle_count(arm,count):return ledger.snapshot()
    ledger.claim(arm,"GENERATION")
    try:raw=transport.send(arm,"GENERATION")
    except Exception:
        ledger.unknown(arm,"GENERATION")
        return ledger.snapshot()
    ledger.settle_generation(arm,raw)
    return ledger.snapshot()


def preflight():
    bundle=own.prepare()
    d.frozen_requests(bundle)
    root=local_root()
    import openai,httpx
    try:
        configured_credentials()
        configured=True
    except (ValueError,OSError,RuntimeError):
        configured=False
    return {"mode":"LOCAL_PREFLIGHT_ONLY","proposal_manifest_verified":True,
            "model_candidate":p.MODEL,"max_standard_generation_estimate_usd":str(p.estimated_cost(d.INPUT_CAP,d.OUTPUT_CAP)*len(p.ORDER)),
            "proposed_token_budget_usd":str(p.PROPOSED_CAP),
            "approval_file_present":(root/"approval.json").is_file(),
            "existing_dotenv_model_and_key_valid":configured,
            "sdk_verified":openai.__version__==d.SDK_VERSION and httpx.__version__==d.HTTPX_VERSION,
            "private_run_exists":(root/"collection.sqlite3").exists(),
            "provider_calls":0,"candidate_execution_authorized":False,
            "model_launch_allowed":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect",action="store_true")
    parser.add_argument("--approval-sha256")
    args=parser.parse_args()
    if not args.collect:
        print(json.dumps(preflight(),sort_keys=True,indent=2))
        return 0
    need(args.approval_sha256 is not None,"Explicit operator approval SHA required")
    root=local_root()
    b=own.prepare()
    # No real client or new DB until consent and credential checked.
    approval(root,args.approval_sha256,b)
    configured_credentials()
    ledger=LiveLedger(root,b,args.approval_sha256)
    transport=LiveTransport(ledger)
    try:
        # One arm per explicit invocation. No automatic batch dispatch.
        result=collect_next(ledger,transport)
        print(json.dumps(result,sort_keys=True,indent=2))
        return 2 if result["blocked"] else 0
    finally:transport.close()


if __name__=="__main__":
    try:raise SystemExit(main())
    except (ValueError,RuntimeError,OSError) as exc:
        # Avoid printing provider body, credentials, project identity or paths.
        print(json.dumps({"status":"BLOCKED_LOCAL_ADMISSION","error_type":type(exc).__name__}))
        raise SystemExit(2)
