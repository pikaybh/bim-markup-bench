"""Approved live adapter tested only with intercepted SDK HTTP and fake approval."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json,os,unittest
import httpx,openai
from src.runner import own_pilot_live_collection as live
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest
from tools import creation_guidance_ablation_live as w


class LiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=TemporaryDirectory();cls.addClassCleanup(t.cleanup)
        cls.inputs=w.off.Inputs(Path(t.name))

    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        e=patch.dict(os.environ,{"LOCALAPPDATA":t.name});e.start();self.addCleanup(e.stop)
        self.cfg={"model":p.MODEL,"api_key":"offline-test-only","organization":None,"project":None}
        c=patch.object(live,"configured_credentials",return_value=self.cfg);c.start();self.addCleanup(c.stop)
        self.root=w.local_root();self.root.mkdir()
        now=datetime.now(timezone.utc);fmt=lambda x:x.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.data={"protocol_id":w.PROTOCOL,"manifest_sha256":w.PIN,"model":p.MODEL,
            "max_token_cost_usd":"0.30","approved_scope":"OWN_GUIDANCE_ABLATION_36_SLOT_COLLECTION_ONLY",
            "cache_policy":live.CACHE_POLICY,"authorize_collection":True,"authorize_own_source_transfer":True,
            "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,"authorize_candidate_execution":False,
            "operator":"OFFLINE_FIXTURE_ONLY","approved_at_utc":fmt(now-timedelta(minutes=1)),
            "expires_at_utc":fmt(now+timedelta(hours=1)),"organization":None,"project":None}
        self.calls=[]
        self.mode="normal"
        m=patch.object(w.Transport,"_make_http_client",side_effect=lambda **kw:httpx.Client(
            transport=httpx.MockTransport(self.handler),**kw))
        m.start();self.addCleanup(m.stop)

    def approve(self,**kw):
        raw=d.render(self.data|kw).encode()
        (self.root/"approval.json").write_bytes(raw);return digest(raw)

    def handler(self,req):
        body=json.loads(req.content);path=req.url.path
        slot=next(k for k,v in self.inputs.requests.items()
                  if body==(p.count_request(v) if path==d.COUNT_PATH else v))
        self.calls.append((slot,path))
        if path==d.COUNT_PATH:
            return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":7000})
        if self.mode=="timeout":raise httpx.ReadTimeout("mock timeout")
        return httpx.Response(200,json={"id":"resp_"+slot.replace("/","_").replace("-","_"),
            "object":"response","model":p.MODEL,"status":"completed","service_tier":"default",
            "usage":{"input_tokens":7000,"output_tokens":300,"total_tokens":7300,
                     "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":6997,
                        "cache_write_tokens_details":{"ttl_30m_tokens":6997,"ttl_12h_tokens":0}},
                     "output_tokens_details":{"reasoning_tokens":60}},
            "output":[{"type":"message","role":"assistant","status":"completed",
                       "content":[{"type":"output_text","text":"intentionally invalid mock submission"}]}]})

    def step(self,l):
        tr=w.Transport(l)
        try:return w.collect_next(l,tr)
        finally:tr.close()

    def test_preflight_and_denial(self):
        s=w.preflight(self.inputs)
        self.assertEqual(s["provider_calls"],0);self.assertFalse(s["approval_file_present"])
        for changes in (None,{"max_token_cost_usd":"0.075"},{"authorize_candidate_execution":True},
                        {"authorize_own_source_transfer":False},{"organization":"org-other"},
                        {"expires_at_utc":"2020-01-01T00:00:00Z"},{"approved_scope":"OWN_CRUD_NINE_SLOT_COLLECTION_ONLY"}):
            sha="0"*64 if changes is None else self.approve(**changes)
            with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.inputs,sha)
        self.assertFalse((self.root/"collection.sqlite3").exists())
        self.assertFalse((self.root/"run-claimed.json").exists())
        self.assertEqual(self.calls,[])

    def test_full_ordered_wire_and_reopen(self):
        sha=self.approve()
        for _ in self.inputs.order:
            s=self.step(w.Ledger(self.root,self.inputs,sha))
            self.assertFalse(s["blocked"])
        self.assertEqual(self.calls,[(slot,path) for slot in self.inputs.order for path in (d.COUNT_PATH,d.GEN_PATH)])
        self.assertEqual(s["accounted_with_count_contingency_micro_usd"],62100)
        self.assertEqual(s["reserved_estimated_micro_usd"],0)
        self.assertEqual(s["potential_generation_attempts"],36)
        self.assertEqual(len(s["response_artifacts"]),36)
        self.assertTrue(all(r["state"]==d.TERMINAL[1] for r in s["rows"]))
        self.assertEqual(s["evaluation_artifacts"],[])
        self.step(w.Ledger(self.root,self.inputs,sha))
        self.assertEqual(len(self.calls),72)

    def test_timeout_and_reopen(self):
        sha=self.approve();self.mode="timeout"
        s=self.step(w.Ledger(self.root,self.inputs,sha))
        self.assertTrue(s["blocked"])
        self.assertEqual(s["rows"][0]["state"],"UNKNOWN_GENERATION")
        self.assertEqual(s["reserved_estimated_micro_usd"],270000)
        self.step(w.Ledger(self.root,self.inputs,sha))
        self.assertEqual(len(self.calls),2)

    def test_revocation_and_wire_reuse(self):
        sha=self.approve();l=w.Ledger(self.root,self.inputs,sha)
        tr=w.Transport(l);self.addCleanup(tr.close)
        slot=self.inputs.order[0];l.claim(slot,"COUNT")
        self.approve(operator="CHANGED")
        # The SDK wraps the request-hook rejection as a connection error.
        # Assert the original denial and that the wire handler was never called.
        with self.assertRaises(openai.APIConnectionError) as blocked:
            tr.send(slot,"COUNT")
        self.assertIsInstance(blocked.exception.__cause__,TextSubmissionBlocked)
        self.assertIn("Approval hash mismatch",str(blocked.exception.__cause__))
        self.assertEqual(self.calls,[])
        self.approve()
        with self.assertRaises(TextSubmissionBlocked):tr.send(slot,"COUNT")
        self.assertEqual(self.calls,[])

    def test_missing_db_and_different_approval_no_reinit(self):
        sha=self.approve();l=w.Ledger(self.root,self.inputs,sha)
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.inputs,self.approve(operator="NEW"))
        self.approve()
        l.db.unlink()
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.inputs,sha)
        with self.assertRaises(TextSubmissionBlocked):l.snapshot()
        l.db.touch()
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.inputs,sha)
        self.assertEqual(l.db.stat().st_size,0)
        self.assertEqual(self.calls,[])

    def test_wrong_ledger_and_changed_wire_body(self):
        sha=self.approve();l=w.Ledger(self.root,self.inputs,sha)
        with self.assertRaises(TextSubmissionBlocked):w.Transport(object())
        tr=w.Transport(l);self.addCleanup(tr.close)
        slot=self.inputs.order[0];l.claim(slot,"COUNT")
        req=self.inputs.requests[slot];old=req["input"];req["input"]=old+" "
        try:
            with self.assertRaises(TextSubmissionBlocked):tr.send(slot,"COUNT")
        finally:req["input"]=old
        self.assertEqual(self.calls,[])

if __name__=="__main__":unittest.main()
