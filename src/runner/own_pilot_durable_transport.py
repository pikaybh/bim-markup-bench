"""Durable OWN pilot dispatch rehearsal, with actual SDK wire encoding.

All HTTP is intercepted by MockTransport. No live client factory is exposed.
Persist request identities, states, accounting and bounded mock response bytes.
Never persist prompts or credentials. A future approved live adapter must separately bind the
owner authorization, billing, and native execution gates.
"""
from __future__ import annotations
from contextlib import contextmanager, closing
from decimal import Decimal, ROUND_CEILING
import json
from pathlib import Path
import sqlite3

from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import need,digest,_pairs,_constant
from src.runner.matched_source_access_candidate import render,INPUT_CAP,OUTPUT_CAP

MANIFEST_SHA="d920f8e7e82dcb18db2b2d17422ac316387aecf01555a4f23836ea391c8cd53b"
CAP_MICRO=int(p.PROPOSED_CAP*1000000)
RESERVE_MICRO=int(p.estimated_cost(INPUT_CAP,OUTPUT_CAP)*1000000)
SDK_VERSION="2.48.0"
HTTPX_VERSION="0.28.1"
TERMINAL=("TEXT_VALIDATED_NATIVE_EXECUTION_NOT_AUTHORIZED",
          "RESPONSE_REJECTED_USAGE_ACCOUNTED","INCOMPLETE_USAGE_ACCOUNTED")
PENDING=("COUNT_IN_FLIGHT","GENERATION_IN_FLIGHT")
MODE="OFFLINE_SDK_MOCK_HTTP_ARTIFACT_V2"
MAX_RESPONSE_BYTES=1024*1024
COUNT_PATH="/v1/responses/input_tokens"
GEN_PATH="/v1/responses"


def response_integer(text):
    # Provider epoch timestamps have ten digits; separate from edit offsets.
    need(len(text)<=19,"Response integer exceeds signed 64-bit text bound")
    value=int(text)
    need(-(2**63)<=value<2**63,"Response integer out of range")
    return value


def frozen_requests(bundle):
    path=own.ROOT/p.MANIFEST_PATH
    raw=path.read_bytes()
    need(digest(raw)==MANIFEST_SHA,"Frozen proposal drift")
    m=json.loads(raw)
    need(m["approved"] is False and m["approved_spend_usd"]=="0",
         "Unexpected approval in frozen proposal")
    reqs={a:p.request(bundle,a) for a in p.ORDER}
    for a,r in reqs.items():
        need(digest(render(r).encode())==m["arms"][a]["request_sha256"] and
             digest(render(p.count_request(r)).encode())==m["arms"][a]["count_request_sha256"],
             "Request identity changed")
    return reqs,m


class Ledger:
    """One rehearsal DB. No cross-database/global live spend authority.

    Any persisted in-flight state forbids another dispatch, even on reopening.
    Only the original owning process can finish its in-flight transition,
    via a random token held in memory; no token recovery or retry interface.
    """
    # Defaults preserve the historical three-slot ledger policy and bytes.
    order=p.ORDER
    cap_micro=CAP_MICRO
    reserve_micro=RESERVE_MICRO
    manifest_sha=MANIFEST_SHA

    def _frozen_requests(self,bundle):
        return frozen_requests(bundle)

    def __init__(self,path,bundle):
        self.path=Path(path)
        need(self.path.is_absolute() and self.path.suffix==".sqlite3"
             and self.path.parent.is_dir() and not self.path.parent.is_symlink()
             and not self.path.is_symlink() and not self.path.is_dir(),"Unsafe ledger path")
        self.bundle=bundle
        self.requests,m=self._frozen_requests(bundle)
        self.policy=self._policy_body()
        self._claims={}
        with closing(self._connect()) as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("CREATE TABLE IF NOT EXISTS policy (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)")
            c.execute("""CREATE TABLE IF NOT EXISTS slots (
                ordinal INTEGER PRIMARY KEY, arm TEXT UNIQUE NOT NULL,
                request_sha TEXT NOT NULL, count_sha TEXT NOT NULL,
                state TEXT NOT NULL, count INTEGER,
                response_sha TEXT UNIQUE, receipt TEXT, held_micro INTEGER NOT NULL,
                accounted_micro INTEGER NOT NULL DEFAULT 0, claim_sha TEXT,
                CHECK(held_micro>=0),CHECK(accounted_micro>=0))""")
            c.execute("""CREATE TABLE IF NOT EXISTS count_artifacts (
                arm TEXT PRIMARY KEY, body BLOB NOT NULL, body_sha TEXT NOT NULL,
                request_sha TEXT NOT NULL, CHECK(length(body)>0))""")
            c.execute("""CREATE TABLE IF NOT EXISTS response_artifacts (
                arm TEXT PRIMARY KEY, body BLOB NOT NULL, body_sha TEXT NOT NULL,
                request_sha TEXT NOT NULL, CHECK(length(body)>0))""")
            c.execute("""CREATE TABLE IF NOT EXISTS evaluation_artifacts (
                arm TEXT PRIMARY KEY, response_body_sha TEXT NOT NULL,
                state TEXT NOT NULL, result BLOB, result_sha TEXT, report TEXT)""")
            row=c.execute("SELECT body FROM policy WHERE id=1").fetchone()
            if row is None:
                need(c.execute("SELECT COUNT(*) FROM slots").fetchone()[0]==0,"Partial ledger")
                c.execute("INSERT INTO policy VALUES(1,?)",(self.policy,))
                for i,a in enumerate(self.order):
                    c.execute("INSERT INTO slots(ordinal,arm,request_sha,count_sha,state,held_micro) VALUES(?,?,?,?,?,?)",
                        (i,a,m["arms"][a]["request_sha256"],m["arms"][a]["count_request_sha256"],
                         "RESERVED_UNSENT",self.reserve_micro))
            else:need(row[0]==self.policy,"Stale ledger policy")
            self._validate(c)
            c.commit()

    def _policy_body(self):
        return render({"mode":MODE,"manifest_sha256":MANIFEST_SHA,
                       "cap_micro":CAP_MICRO,"reserve_micro":RESERVE_MICRO})

    def _connect(self):
        need(not self.path.is_symlink(),"Unsafe ledger path")
        c=sqlite3.connect(str(self.path),isolation_level=None,timeout=10)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA busy_timeout=10000")
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=FULL")
        return c

    def _validate(self,c):
        row=c.execute("SELECT body FROM policy WHERE id=1").fetchone()
        need(row is not None and row[0]==self.policy,"Ledger policy mismatch")
        rows=c.execute("SELECT * FROM slots ORDER BY ordinal").fetchall()
        need(tuple(r["arm"] for r in rows)==self.order,"Slot roster mismatch")
        for r in rows:
            req=self.requests[r["arm"]]
            need(r["request_sha"]==digest(render(req).encode()) and
                 r["count_sha"]==digest(render(p.count_request(req)).encode()),
                 "Slot request hash mismatch")
            need(r["state"] in ("RESERVED_UNSENT","COUNT_READY","UNKNOWN_COUNT","UNKNOWN_GENERATION")+PENDING+TERMINAL,
                 "Unknown ledger state")
            need(r["held_micro"]>=0 and r["accounted_micro"]>=0,"Invalid ledger amount")
            if r["state"] in TERMINAL:
                need(r["held_micro"]==0 and r["receipt"] is not None
                     and r["response_sha"] is not None,"Incomplete terminal receipt")
            else:need(r["held_micro"]>=self.reserve_micro and r["accounted_micro"]==0,
                      "Unsettled reserve missing")
        for artifact in c.execute("SELECT * FROM count_artifacts"):
            slot=next((r for r in rows if r["arm"]==artifact["arm"]),None)
            need(slot is not None and slot["count_sha"]==artifact["request_sha"] and
                 slot["state"] not in ("RESERVED_UNSENT","COUNT_IN_FLIGHT") and
                 0<len(artifact["body"])<=MAX_RESPONSE_BYTES and
                 digest(artifact["body"])==artifact["body_sha"],"Count artifact binding invalid")
        for artifact in c.execute("SELECT * FROM response_artifacts"):
            slot=next((r for r in rows if r["arm"]==artifact["arm"]),None)
            need(slot is not None and slot["request_sha"]==artifact["request_sha"] and
                 slot["state"] in TERMINAL+("UNKNOWN_GENERATION",) and
                 0<len(artifact["body"])<=MAX_RESPONSE_BYTES and
                 digest(artifact["body"])==artifact["body_sha"],"Response artifact binding invalid")
        for slot in rows:
            if slot["state"] in TERMINAL:
                need(c.execute("SELECT 1 FROM response_artifacts WHERE arm=?",
                               (slot["arm"],)).fetchone() is not None,"Terminal response artifact missing")
        for ev in c.execute("SELECT * FROM evaluation_artifacts"):
            art=c.execute("SELECT body_sha FROM response_artifacts WHERE arm=?",(ev["arm"],)).fetchone()
            slot=next((r for r in rows if r["arm"]==ev["arm"]),None)
            need(art is not None and art["body_sha"]==ev["response_body_sha"] and
                 slot is not None and slot["state"]==TERMINAL[0] and
                 ev["state"] in ("EVALUATION_IN_FLIGHT","PASS","REJECTED","BLOCKED"),
                 "Evaluation artifact binding invalid")
            if ev["state"]=="PASS":
                need(ev["result"] is not None and 0<len(ev["result"])<=256*1024 and
                     digest(ev["result"])==ev["result_sha"] and ev["report"] is not None,
                     "Evaluated result corrupted")
            else:
                need(ev["result"] is None and ev["result_sha"] is None,
                     "Unexpected ungraded result")
        return rows

    @contextmanager
    def _tx(self):
        with closing(self._connect()) as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                rows=self._validate(c)
                yield c,rows
                c.commit()
            except BaseException:
                c.rollback()
                raise

    @staticmethod
    def _next(rows):
        remaining=[r for r in rows if r["state"] not in TERMINAL]
        return remaining[0] if remaining else None

    def snapshot(self):
        with self._tx() as (c,rows):
            held=sum(r["held_micro"] for r in rows)
            accounted=sum(r["accounted_micro"] for r in rows)
            artifacts=[dict(x) for x in c.execute(
                "SELECT arm,body_sha,request_sha,length(body) AS body_bytes FROM response_artifacts ORDER BY arm")]
            evaluations=[dict(x) for x in c.execute(
                "SELECT arm,response_body_sha,state,result_sha,length(result) AS result_bytes FROM evaluation_artifacts ORDER BY arm")]
            counts=[dict(x) for x in c.execute(
                "SELECT arm,body_sha,request_sha,length(body) AS body_bytes FROM count_artifacts ORDER BY arm")]
            return {"count_artifacts":counts,"response_artifacts":artifacts,"evaluation_artifacts":evaluations,
                    "mode":MODE,"manifest_sha256":self.manifest_sha,
                    "rows":[{k:r[k] for k in ("arm","request_sha","count_sha","state","count",
                           "response_sha","held_micro","accounted_micro")} |
                            {"receipt":json.loads(r["receipt"]) if r["receipt"] else None}
                            for r in rows],
                    "held_hypothetical_micro_usd":held,"accounted_hypothetical_micro_usd":accounted,
                    "cap_micro_usd":self.cap_micro,
                    "blocked":any(r["state"] in PENDING+("UNKNOWN_COUNT","UNKNOWN_GENERATION") for r in rows),
                    "actual_provider_charge_usd":None,"real_provider_calls":0,
                    "approved_spend_usd":"0","model_launch_allowed":False,
                    "native_execution_authorized":False}

    def claim(self,arm,stage):
        import secrets
        need(stage in ("COUNT","GENERATION"),"Unknown stage")
        expected="RESERVED_UNSENT" if stage=="COUNT" else "COUNT_READY"
        token=secrets.token_hex(32)
        with self._tx() as (c,rows):
            current=self._next(rows)
            need(current is not None and current["arm"]==arm and current["state"]==expected,
                 "Ordered slot unavailable; no replay after dispatch")
            need(not any(r["state"] in PENDING+("UNKNOWN_COUNT","UNKNOWN_GENERATION") for r in rows),
                 "Uncertain prior attempt")
            need(sum(r["held_micro"]+r["accounted_micro"] for r in rows)<=self.cap_micro,
                 "Reservation exceeds cap")
            c.execute("UPDATE slots SET state=?,claim_sha=? WHERE arm=?",
                      (stage+"_IN_FLIGHT",digest(token.encode()),arm))
        self._claims[arm,stage]=token

    def _claimed(self,c,arm,stage):
        token=self._claims.get((arm,stage))
        row=c.execute("SELECT * FROM slots WHERE arm=?",(arm,)).fetchone()
        need(token is not None and row is not None and
             row["state"]==stage+"_IN_FLIGHT" and
             row["claim_sha"]==digest(token.encode()),"No matching in-process dispatch claim")
        return row

    def unknown(self,arm,stage):
        with self._tx() as (c,_):
            self._claimed(c,arm,stage)
            c.execute("UPDATE slots SET state=?,claim_sha=NULL WHERE arm=?",("UNKNOWN_"+stage,arm))
        self._claims.pop((arm,stage),None)

    def settle_count(self,arm,count):
        with self._tx() as (c,_):
            self._claimed(c,arm,"COUNT")
            valid=type(count) is int and 0<count<=INPUT_CAP
            c.execute("UPDATE slots SET state=?,count=?,claim_sha=NULL WHERE arm=?",
                ("COUNT_READY" if valid else "UNKNOWN_COUNT",count if valid else None,arm))
        self._claims.pop((arm,"COUNT"),None)
        return valid

    def settle_generation(self,arm,body):
        need(type(body) is bytes and 0<len(body)<=MAX_RESPONSE_BYTES,"Bounded response bytes required")
        # Raw bytes and receipt settle in the SAME transaction.
        try:
            response=json.loads(body.decode("utf8","strict"),object_pairs_hook=_pairs,
                                parse_int=response_integer,parse_constant=_constant)
        except (ValueError,UnicodeError,RecursionError):
            response={}
        if type(response) is not dict or response.get("object")!="response" or response.get("service_tier")!="default":
            response={}
        # Separately billed cache writes have no verified price in this proposal.
        if type(response) is dict and type(response.get("usage")) is dict:
            details=response["usage"].get("input_tokens_details")
            if type(details) is dict and "cache_write_tokens" in details:
                value=details["cache_write_tokens"]
                if type(value) is not int or value!=0:response={}
        # The accounting/validation engine is reused, but reconstructed from
        # persisted prior receipts, not a resettable in-memory dispatch state.
        with self._tx() as (c,rows):
            current=self._claimed(c,arm,"GENERATION")
            replay=p.ReceiptReplay(self.bundle)
            replay.next=p.ORDER.index(arm)
            # Replay uses raw IDs in memory; persisted IDs are hashes only.
            rid=response.get("id") if type(response) is dict else None
            rh=digest(rid.encode()) if type(rid) is str else None
            duplicate=rh is not None and any(r["response_sha"]==rh for r in rows)
            replay.admit(arm,current["count"])
            receipt=replay.receive(arm,{} if duplicate else response)
            known=receipt["status"] in TERMINAL
            charge=int((Decimal(receipt.get("estimated_standard_cost_usd","0"))*
                       1000000).to_integral_value(rounding=ROUND_CEILING))
            held=0 if known else max(RESERVE_MICRO,charge)
            c.execute("INSERT INTO response_artifacts VALUES(?,?,?,?)",
                      (arm,body,digest(body),current["request_sha"]))
            c.execute("""UPDATE slots SET state=?,response_sha=?,receipt=?,
                        held_micro=?,accounted_micro=?,claim_sha=NULL WHERE arm=?""",
                      (receipt["status"] if known else "UNKNOWN_GENERATION",
                       rh if known else None,render(receipt),held,charge if known else 0,arm))
        self._claims.pop((arm,"GENERATION"),None)
        return known


class MockSDKTransport:
    """Actual OpenAI SDK with an exclusively in-process HTTP transport.

    No network path or real API key; constructor pins the versions and
    endpoint, disables redirects, proxy env and retries. Handler is a test
    fixture, not a provider response source.
    """
    def __init__(self,handler):
        import openai,httpx
        need(openai.__version__==SDK_VERSION and httpx.__version__==HTTPX_VERSION,
             "Unverified SDK/HTTP client version")
        self.http=httpx.Client(transport=httpx.MockTransport(handler),
                               trust_env=False,follow_redirects=False,timeout=90)
        self.client=openai.OpenAI(api_key="offline-fixture-not-a-secret",
            base_url="https://api.openai.com/v1",max_retries=0,
            timeout=90,http_client=self.http)

    def count(self,req):
        result=self.client.responses.input_tokens.with_raw_response.count(**p.count_request(req))
        body=result.http_response.content
        need(0<len(body)<=MAX_RESPONSE_BYTES,"Bounded count response required")
        data=json.loads(body.decode("utf8","strict"),object_pairs_hook=_pairs,
                        parse_int=response_integer,parse_constant=_constant)
        need(type(data) is dict and data.get("object")=="response.input_tokens",
             "Unexpected count receipt object")
        return data.get("input_tokens")

    def generate(self,req):
        result=self.client.responses.with_raw_response.create(**req)
        body=result.http_response.content
        need(type(body) is bytes and 0<len(body)<=MAX_RESPONSE_BYTES,"Bounded raw response required")
        return body

    def close(self):self.client.close()


def rehearse_next(ledger,transport):
    """One slot; a crash after durable claim cannot be retried on reopen."""
    need(type(ledger) is Ledger and type(transport) is MockSDKTransport,"Live or arbitrary transport forbidden")
    snapshot=ledger.snapshot()
    if snapshot["blocked"]:return snapshot
    row=next((r for r in snapshot["rows"] if r["state"] not in TERMINAL),None)
    if row is None:return snapshot
    arm=row["arm"];req=ledger.requests[arm]
    if row["state"]=="RESERVED_UNSENT":
        ledger.claim(arm,"COUNT")
        try:count=transport.count(req)
        except Exception:
            ledger.unknown(arm,"COUNT")
            return ledger.snapshot()
        if not ledger.settle_count(arm,count):return ledger.snapshot()
    ledger.claim(arm,"GENERATION")
    try:response=transport.generate(req)
    except Exception:
        ledger.unknown(arm,"GENERATION")
        return ledger.snapshot()
    # Validation failure/crash after receipt leaves durable in-flight
    # reservation; no fallback dispatch. No execution is performed.
    ledger.settle_generation(arm,response)
    return ledger.snapshot()
