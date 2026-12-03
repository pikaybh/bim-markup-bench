"""Offline durable rehearsal of the frozen 36-slot creation-guidance roster.

No live client, credentials, approval loader, or candidate execution path.
Mock receipts are engineering evidence only, not model outcomes.
"""
from pathlib import Path
import json

from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_live_collection as price
from src.runner import own_crud_live_collection as crud
from src.runner import creation_guidance_candidate as clarified
from src.runner.one_shot_text_transport import need,digest
from tools import creation_guidance_ablation as a

PIN="a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e"
MODE="OWN_GUIDANCE_ABLATION_OFFLINE_COLLECTION_V1"
CAP=300000
RESERVE=price.CACHE_RESERVE_MICRO


class Inputs:
    def __init__(self,folder):
        raw=a.MANIFEST.read_bytes()
        need(digest(raw)==PIN,"Ablation manifest drift")
        m=crud.loads(raw)
        self.requests={};self.entries={};self.bundles={};self.sources={}
        for case,order,row in zip(a.cases(),a.orders(),m["cases"],strict=True):
            task=case["id"]
            need(task==row["task_id"] and list(order)==row["order"] and
                 digest(json.dumps(case,sort_keys=True).encode())==row["case_spec_sha256"],
                 "Task/order drift")
            path=folder/task;path.mkdir()
            source,b=a.prepare(case,path)
            need(b.source_sha==row["source_sha256"],"Source drift")
            for cell in order:
                variant,arm=cell.split("/")
                slot=task+"/"+cell
                self.requests[slot]=(p if variant=="baseline" else clarified).request(b,arm)
                self.entries[slot]={"arm":arm,"task_id":task,"variant":variant,
                                    "source_sha256":b.source_sha}
                self.sources[slot]=source;self.bundles[slot]=b
        self.order=tuple(self.requests)
        self.verify()

    def verify(self):
        raw=a.MANIFEST.read_bytes()
        need(digest(raw)==PIN,"Ablation manifest drift")
        m=crud.loads(raw)
        need(digest(clarified.GUIDE.read_bytes())==a.GUIDE_SHA and
             digest(Path(a.core.__file__).read_bytes())==a.CORE_SHA,"Guide/oracle drift")
        need(m["model"]==p.MODEL and m["slots"]==36 and m["task_count"]==6 and
             m["approved_spend_usd"]=="0" and m["live_launch_allowed"] is False and
             m["total_reserve_micro"]==36*RESERVE<=CAP and
             m["cache_policy"]==price.CACHE_POLICY,"Ablation policy drift")
        order=[];arms={}
        for row in m["cases"]:
            task=row["task_id"]
            for cell in row["order"]:
                slot=task+"/"+cell;order.append(slot)
                variant,arm=cell.split("/")
                expected=row["cells"][cell];e=self.entries[slot]
                req=self.requests[slot];b=self.bundles[slot]
                need(e=={"arm":arm,"task_id":task,"variant":variant,
                         "source_sha256":row["source_sha256"]} and
                     b.source_sha==row["source_sha256"] and
                     digest(self.sources[slot].read_bytes())==b.source_sha and
                     digest(b.base(arm))==expected["base_sha256"] and
                     digest(d.render(req).encode())==expected["request_sha256"] and
                     digest(d.render(p.count_request(req)).encode())==expected["count_request_sha256"],
                     "Slot identity drift")
                arms[slot]=expected
        need(tuple(order)==self.order==tuple(self.requests) and len(set(order))==36,
             "Roster drift")
        return {"arms":arms}


class Ledger(d.Ledger):
    cap_micro=CAP
    reserve_micro=RESERVE
    manifest_sha=PIN

    def __init__(self,path,inputs):
        self.inputs=inputs
        self.order=inputs.order
        super().__init__(path,inputs)

    def _frozen_requests(self,bundle):
        return bundle.requests,bundle.verify()

    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":PIN,"cap_micro":CAP,
                         "reserve_micro":RESERVE,"cache_policy":price.CACHE_POLICY,
                         "approved_spend_usd":"0","provider_allowed":False})

    def _validate(self,c):
        rows=super()._validate(c)
        need(sum(r["held_micro"]+r["accounted_micro"] for r in rows)<=CAP,"Budget exceeded")
        seen=[];pending_seen=False
        for r in rows:
            slot=r["arm"];terminal=r["state"] in d.TERMINAL
            if pending_seen:need(r["state"]=="RESERVED_UNSENT","Out-of-order ledger")
            if not terminal:pending_seen=True
            if r["state"] not in ("RESERVED_UNSENT","COUNT_IN_FLIGHT","UNKNOWN_COUNT"):
                art=c.execute("SELECT * FROM count_artifacts WHERE arm=?",(slot,)).fetchone()
                need(art is not None,"Count missing")
                count=crud.loads(art["body"])
                need(count.get("object")=="response.input_tokens" and
                     type(count.get("input_tokens")) is int and
                     count["input_tokens"]==r["count"] and 0<r["count"]<=d.INPUT_CAP,
                     "Count mismatch")
            if terminal:
                art=c.execute("SELECT * FROM response_artifacts WHERE arm=?",(slot,)).fetchone()
                rec=self._price(slot,r["count"],art["body"],seen)
                need(rec==json.loads(r["receipt"]) and rec["response_id_sha256"]==r["response_sha"] and
                     rec["status"]==r["state"] and
                     rec["estimated_total_with_count_contingency_micro_usd"]==r["accounted_micro"],
                     "Settled receipt changed")
                seen.append(r["response_sha"])
        need(c.execute("SELECT COUNT(*) FROM evaluation_artifacts").fetchone()[0]==0,"Collection only")
        return rows

    def claim(self,arm,stage):
        self.inputs.verify()
        super().claim(arm,stage)

    _price=crud.Ledger._price
    settle_count=price.LiveLedger.settle_count
    settle_generation=crud.Ledger.settle_generation

    def snapshot(self):
        self.inputs.verify()
        s=super().snapshot()
        s["mode"]=MODE
        s["evidence_type"]="MOCK_HTTP_ONLY"
        return s


class MockTransport(d.MockSDKTransport):
    def count(self,req):
        result=self.client.responses.input_tokens.with_raw_response.count(**p.count_request(req))
        raw=result.http_response.content
        need(type(raw) is bytes and 0<len(raw)<=d.MAX_RESPONSE_BYTES,"Bounded count body")
        return raw


def rehearse_next(ledger,transport):
    need(type(ledger) is Ledger and type(transport) is MockTransport,"Offline transport only")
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
