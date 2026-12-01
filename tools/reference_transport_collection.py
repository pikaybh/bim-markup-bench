"""Offline 144-slot factorial receipt collection. No real transport or execution."""
from pathlib import Path
from decimal import Decimal
from collections import Counter
import json,re
from tools import reference_transport_factorial as f
from tools import reference_transport_admission as a
from tools import reference_transport_isolated_controls as controls
from tools import creation_guidance_ablation_collection as old
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_pilot_live_collection as price
from src.runner import own_crud_live_collection as crud
from src.runner.one_shot_text_transport import need,digest

PIN=controls.PIN
CONTROL_PIN="3fe6e593ee9ceb078b748c056a1eab646615c9e36abf50eb49fc1b83fb746309"
MODE="OWN_REF_TRANSPORT_OFFLINE_COLLECTION_V1"
CAP=1200000
RESERVE=price.CACHE_RESERVE_MICRO

class Inputs:
    def __init__(self,folder):
        m=crud.loads(f.MANIFEST.read_bytes())
        self.requests={};self.entries={};self.sources={};self.bundles={}
        for case,order,e in zip(f.cases(),f.orders(),m["cases"],strict=True):
            task=case["id"]
            need(e["task_id"]==task and e["order"]==list(order) and
                 digest(json.dumps(case,sort_keys=True).encode())==e["case_spec_sha256"],"Case/order drift")
            path=Path(folder)/task;path.mkdir()
            source,b=f.prev.prepare(case,path)
            for cell in order:
                doc,transport,arm=cell.split("/")
                slot=task+"/"+cell
                self.requests[slot]=f.f.request(b,arm,doc,transport)
                self.entries[slot]={"task_id":task,"reference":doc,"transport":transport,
                                    "arm":arm,"source_sha256":b.source_sha}
                self.sources[slot]=source;self.bundles[slot]=b
        self.order=tuple(self.requests)
        self.verify()

    def verify(self):
        raw=f.MANIFEST.read_bytes()
        need(digest(raw)==PIN and digest(controls.REPORT.read_bytes())==CONTROL_PIN,"Manifest/control drift")
        m=crud.loads(raw)
        need(m["slots"]==144 and m["task_count"]==12 and m["model"]==p.MODEL and
             m["reserve_micro"]==144*RESERVE<=CAP and m["approved_spend_usd"]=="0" and
             m["live_launch_allowed"] is False and m["actual_execution_authorized"] is False,
             "Policy drift")
        need(digest(Path(f.core.__file__).read_bytes())==f.prev.CORE_SHA,"Grader drift")
        need({doc:{k:digest(v) for k,v in f.f.references(doc).items()} for doc in f.f.DOCS}
             ==m["reference_sha256"],"Reference drift")
        arms={};order=[]
        for e in m["cases"]:
            task=e["task_id"]
            for cell in e["order"]:
                slot=task+"/"+cell;order.append(slot)
                doc,t,arm=cell.split("/")
                b=self.bundles[slot];req=self.requests[slot];expected=e["cells"][cell]
                need(self.entries[slot]=={"task_id":task,"reference":doc,"transport":t,
                     "arm":arm,"source_sha256":e["source_sha256"]} and
                     digest(self.sources[slot].read_bytes())==b.source_sha==e["source_sha256"] and
                     digest(b.base(arm))==expected["base_sha256"] and
                     digest(d.render(req).encode())==expected["request_sha256"] and
                     digest(d.render(p.count_request(req)).encode())==expected["count_request_sha256"],
                     "Slot identity drift")
                arms[slot]=expected
        need(tuple(order)==self.order==tuple(self.requests) and len(set(order))==144,"Roster drift")
        return {"arms":arms}

def priced_receipt(inputs,slot,count,body,prior=()):
    """Strict usage/accounting then independent selected transport validation."""
    need(type(body) is bytes and 0<len(body)<=d.MAX_RESPONSE_BYTES,"Bounded receipt required")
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
         type(count) is int and 0<count==i<=d.INPUT_CAP and o<=d.OUTPUT_CAP and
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
         w12==0 and w30==written and cached+written<=i,"Unpriced/inconsistent cache")
    amount=(Decimal(i-cached-written)*p.INPUT_RATE+Decimal(cached)*price.CACHE_READ_RATE+
            Decimal(w30)*price.CACHE_WRITE_RATE+Decimal(o)*p.OUTPUT_RATE)/1000000
    allowance=Decimal(count)*price.COUNT_ALLOWANCE_RATE/1000000
    charge=price._micro(amount+allowance)
    need(charge<=RESERVE,"Reserve exceeded")
    row={"status":d.TERMINAL[1],"preflight_input_count":count,
         "response_id_sha256":rh,"usage":{"input_tokens":i,"output_tokens":o,"total_tokens":total,
         "cached_tokens":cached,"reasoning_tokens":reasoning},
         "estimated_standard_cost_usd":str(p.estimated_cost(i,o)),
         "reserved_usd":str(p.estimated_cost(d.INPUT_CAP,d.OUTPUT_CAP)),
         "cache_pricing_policy":price.CACHE_POLICY,"cache_write_tokens":written,
         "cache_write_30m_tokens":w30,"cache_write_12h_tokens":w12,"uncached_input_tokens":i-cached-written,
         "estimated_generation_cost_usd":str(amount),"count_request_contingency_usd":str(allowance),
         "estimated_total_with_count_contingency_micro_usd":charge}
    if data.get("status")!="completed":
        row["status"]=d.TERMINAL[2];return row
    e=inputs.entries[slot];arm=e["arm"];transport=e["transport"];b=inputs.bundles[slot]
    # Construct trusted host session outside content-rejection catch: missing
    # source or a changed base is an infrastructure block, not model failure.
    session=a.native_session(transport) if arm=="I_NATIVE" else a.FactorialDocument(
        arm,inputs.sources[slot],source_sha=e["source_sha256"],transport=transport)
    need((b.base(arm)==b"" if arm=="I_NATIVE" else session.base==b.base(arm)),"Base drift")
    try:
        items=data["output"];need(type(items) is list,"Output missing")
        messages=[]
        for item in items:
            need(type(item) is dict,"Invalid item")
            if item.get("type")=="reasoning":continue
            need(item.get("type")=="message" and item.get("role")=="assistant" and
                 item.get("status")=="completed","Unexpected item")
            messages.append(item)
        need(len(messages)==1,"One message required")
        content=messages[0]["content"]
        need(type(content) is list and len(content)==1 and
             content[0].get("type")=="output_text" and type(content[0].get("text")) is str,"Text required")
        raw=content[0]["text"].encode("utf8","strict")
        row.update(submission_bytes=len(raw),submission_sha256=digest(raw))
        rec=session.submit(raw)
    except (ValueError,UnicodeError,KeyError,TypeError,AttributeError,RecursionError):
        return row
    need(rec.submission_sha256==digest(raw) and rec.base_sha256==digest(b.base(arm)),"Admission drift")
    row.update(status=d.TERMINAL[0],final_sha256=rec.final_sha256)
    return row

class Ledger(d.Ledger):
    cap_micro=CAP;reserve_micro=RESERVE;manifest_sha=PIN
    def __init__(self,path,inputs):
        self._receipt_cache={}
        self.inputs=inputs;self.order=inputs.order
        super().__init__(path,inputs)
    def _frozen_requests(self,bundle):
        return bundle.requests,bundle.verify()
    def claim(self,arm,stage):
        self.inputs.verify()
        super().claim(arm,stage)
    settle_count=price.LiveLedger.settle_count
    settle_generation=crud.Ledger.settle_generation
    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":PIN,"controls_sha256":CONTROL_PIN,
            "cap_micro":CAP,"reserve_micro":RESERVE,"cache_policy":price.CACHE_POLICY,
            "approved_spend_usd":"0","provider_allowed":False})
    def _price(self,slot,count,body,prior):
        # Cache only exact immutable receipt validation within this process.
        # Every transaction rehashes persisted body and checks row consistency;
        # duplicate IDs are always checked against all earlier rows.
        key=(slot,count,digest(body))
        if key not in self._receipt_cache:
            self._receipt_cache[key]=priced_receipt(self.inputs,slot,count,body,())
        rec=self._receipt_cache[key]
        need(rec["response_id_sha256"] not in prior,"Duplicate response ID")
        return rec.copy()
    def _validate(self,c):
        rows=super()._validate(c)
        need(sum(r["held_micro"]+r["accounted_micro"] for r in rows)<=CAP,"Budget exceeded")
        pending=False;seen=[]
        for r in rows:
            terminal=r["state"] in d.TERMINAL;slot=r["arm"]
            if pending:need(r["state"]=="RESERVED_UNSENT","Out-of-order ledger")
            if not terminal:pending=True
            if r["state"] not in ("RESERVED_UNSENT","COUNT_IN_FLIGHT","UNKNOWN_COUNT"):
                art=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
                need(art is not None,"Count missing")
                count=crud.loads(art["body"])
                need(count.get("object")=="response.input_tokens" and
                     type(count.get("input_tokens")) is int and
                     count["input_tokens"]==r["count"] and 0<r["count"]<=d.INPUT_CAP,"Count mismatch")
            if terminal:
                art=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
                rec=self._price(slot,r["count"],art["body"],seen)
                need(rec==json.loads(r["receipt"]) and rec["response_id_sha256"]==r["response_sha"] and
                     rec["status"]==r["state"] and rec["estimated_total_with_count_contingency_micro_usd"]==r["accounted_micro"],"Settled receipt changed")
                seen.append(r["response_sha"])
        need(c.execute("SELECT COUNT(*) FROM evaluation_artifacts").fetchone()[0]==0,"Collection only")
        # Reject spurious claims/receipts and artifact rows even if a tampered
        # ledger still satisfies a state name. Unknown states stay blocked.
        for r in rows:
            state=r["state"]
            need((r["claim_sha"] is not None)==(state in d.PENDING),"Claim/state mismatch")
            if state=="RESERVED_UNSENT":
                need(r["count"] is None and r["receipt"] is None and r["response_sha"] is None,
                     "Unexpected unsent receipt")
            if state in d.TERMINAL:
                need(r["held_micro"]==0,"Terminal reserve")
        return rows
    def snapshot(self):
        self.inputs.verify()
        s=super().snapshot();s["mode"]=MODE;s["evidence_type"]="MOCK_HTTP_ONLY"
        return s

MockTransport=old.MockTransport

def rehearse_next(ledger,transport):
    need(type(ledger) is Ledger and type(transport) is MockTransport,"Offline binding only")
    s=ledger.snapshot()
    if s["blocked"]:return s
    row=next((r for r in s["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return s
    slot=row["arm"];req=ledger.requests[slot]
    if row["state"]=="RESERVED_UNSENT":
        ledger.claim(slot,"COUNT")
        try:raw=transport.count(req)
        except Exception:
            ledger.unknown(slot,"COUNT");return ledger.snapshot()
        if not ledger.settle_count(slot,raw):return ledger.snapshot()
    ledger.claim(slot,"GENERATION")
    try:raw=transport.generate(req)
    except Exception:
        ledger.unknown(slot,"GENERATION");return ledger.snapshot()
    ledger.settle_generation(slot,raw)
    return ledger.snapshot()
