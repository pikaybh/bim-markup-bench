"""Offline wire/reopen tests; no provider traffic or native candidate execution."""
import json,os,unittest
from datetime import datetime,timezone,timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
import httpx
from tools import external_bim_edit_v2_live as w
from src.runner.one_shot_text_transport import TextSubmissionBlocked
class V2Wire(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.i=w.Inputs()
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        p=patch.dict(os.environ,{"LOCALAPPDATA":t.name});p.start();self.addCleanup(p.stop)
        self.root=w.local_root();self.root.mkdir()
        cfg={"model":w.p.MODEL,"api_key":"offline-fixture-only","organization":None,"project":None}
        p=patch.object(w.live,"configured_credentials",return_value=cfg);p.start();self.addCleanup(p.stop)
        p=patch.object(w.Transport,"_make_http_client",side_effect=lambda **kw:httpx.Client(transport=httpx.MockTransport(self.handler),**kw));p.start();self.addCleanup(p.stop)
        now=datetime.now(timezone.utc);fmt=lambda x:x.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.ap={"protocol_id":w.v.PROTOCOL,"manifest_sha256":w.PIN,"historical_result_sha256":w.v.HISTORICAL_SHA,
           "publisher_identity_sha256":w.c.RIGHTS_SHA,"model":w.p.MODEL,"approved_scope":w.SCOPE,"max_token_cost_usd":"2.30",
           "rates_per_million":w.c.old.RATES,"cache_policy":w.live.CACHE_POLICY,"authorize_collection":True,
           "authorize_masked_public_observation_transfer":True,"public_license_basis_and_metadata_limits_reviewed":True,
           "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,"authorize_candidate_execution":False,
           "operator":"OFFLINE_FIXTURE_ONLY","approved_at_utc":fmt(now-timedelta(minutes=1)),"expires_at_utc":fmt(now+timedelta(hours=1)),
           "organization":None,"project":None}
        self.calls=[];self.overcap=False
        self.wires={(path,w.d.render(body)):a for a,r in self.i.requests.items() for path,body in
            ((w.d.COUNT_PATH,w.p.count_request(r)),(w.d.GEN_PATH,r))}
    def approve(self,**kw):
        raw=w.d.render(self.ap|kw).encode();(self.root/"approval.json").write_bytes(raw);return w.digest(raw)
    def handler(self,req):
        path=req.url.path;slot=self.wires[(path,w.d.render(json.loads(req.content)))]
        self.assertEqual(req.url.host,"api.openai.com");self.calls.append((slot,path))
        if path==w.d.COUNT_PATH:return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":260001 if self.overcap else 200000})
        arm=slot.rsplit("/",1)[1];text="invalid offline fixture"
        if arm=="I_NATIVE":text=w.d.render({"filename":"solution.py","base_sha256":w.digest(b""),"edits":[{"old":"","new":"import ifcopenshell\nf=ifcopenshell.open('/input/input.ifc')\nf.write('/output/result.ifc')\n"}]})
        return httpx.Response(200,json={"id":"resp_v2_fixture_"+slot.replace("/","_").replace("-","_"),"object":"response",
            "model":w.p.MODEL,"status":"completed","service_tier":"default","usage":{"input_tokens":200000,"output_tokens":500,"total_tokens":200500,
            "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":200000,"cache_write_tokens_details":{"ttl_30m_tokens":200000,"ttl_12h_tokens":0}},
            "output_tokens_details":{"reasoning_tokens":200}},
            "output":[{"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":text}]}]})
    def step(self,l):
        tr=w.Transport(l)
        try:return w.collect_next(l,tr)
        finally:tr.close()
    def test_approval_denial(self):
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.i,"0"*64)
        sha=self.approve(protocol_id=w.c.PROTOCOL)
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.i,sha)
        self.assertFalse((self.root/"run-claimed.json").exists());self.assertEqual(self.calls,[])
    def test_reopen_and_cap(self):
        sha=self.approve();l=w.Ledger(self.root,self.i,sha)
        q=self.step(l);self.assertFalse(q["blocked"])
        q=self.step(w.Ledger(self.root,self.i,sha));self.assertFalse(q["blocked"])
        self.assertEqual([r["state"] for r in q["rows"][:2]],[w.d.TERMINAL[1],w.d.TERMINAL[0]])
        self.assertEqual(q["accounted_with_count_contingency_micro_usd"],90500)
        self.overcap=True;q=self.step(w.Ledger(self.root,self.i,sha));self.assertTrue(q["blocked"])
        self.assertEqual(q["rows"][2]["state"],"UNKNOWN_COUNT")
        q=self.step(w.Ledger(self.root,self.i,sha));self.assertTrue(q["blocked"])
        self.assertEqual(self.calls,[(s,p) for s in self.i.order[:2] for p in (w.d.COUNT_PATH,w.d.GEN_PATH)]+[(self.i.order[2],w.d.COUNT_PATH)])
        self.assertFalse(q["evaluation_artifacts"])
if __name__=="__main__":unittest.main()
