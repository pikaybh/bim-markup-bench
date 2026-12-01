"""Original external source: metadata mask and exact guarded HTTP regression.
No actual inference or generated code execution.
"""
from datetime import datetime,timezone,timedelta
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import json,os,re,unittest
import httpx
from lxml import etree
from tools import external_bim_edit_live as w
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.i=w.s.Inputs()
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        e=patch.dict(os.environ,{"LOCALAPPDATA":t.name});e.start();self.addCleanup(e.stop)
        self.cfg={"model":w.p.MODEL,"api_key":"offline-fixture-only","organization":None,"project":None}
        c=patch.object(w.live,"configured_credentials",return_value=self.cfg);c.start();self.addCleanup(c.stop)
        self.root=w.local_root();self.root.mkdir()
        m=w.frozen(self.i);now=datetime.now(timezone.utc);fmt=lambda x:x.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.ap={"protocol_id":w.s.PROTOCOL,"manifest_sha256":w.PIN,"task_id":w.s.TASK,
                 "source_sha256":w.s.SOURCE_SHA,"shared_sha256":m["shared_sha256"],"model":w.p.MODEL,
                 "approved_scope":"ONE_PUBLIC_BIM_EDIT_TASK_THREE_ARM_COLLECTION_ONLY","max_token_cost_usd":"0.15",
                 "rates_per_million":w.RATES,"cache_policy":w.live.CACHE_POLICY,"authorize_collection":True,
                 "authorize_masked_public_observation_transfer":True,"public_license_basis_and_metadata_limits_reviewed":True,
                 "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,"authorize_candidate_execution":False,
                 "operator":"OFFLINE_FIXTURE_ONLY","approved_at_utc":fmt(now-timedelta(minutes=1)),
                 "expires_at_utc":fmt(now+timedelta(hours=1)),"organization":None,"project":None}
        self.calls=[];self.mode="normal"
        p=patch.object(w.Transport,"_make_http_client",side_effect=lambda **kw:httpx.Client(transport=httpx.MockTransport(self.handler),**kw))
        p.start();self.addCleanup(p.stop)
        self.wires={(path,w.d.render(body)):a for a,r in self.i.requests.items() for path,body in (
            (w.d.COUNT_PATH,w.p.count_request(r)),(w.d.GEN_PATH,r))}
    def approve(self,**changes):
        raw=w.d.render(self.ap|changes).encode();(self.root/"approval.json").write_bytes(raw);return digest(raw)
    def envelope(self,arm,old,new):
        return w.d.render({"filename":"solution.py" if arm=="I_NATIVE" else "building.xml",
                           "base_sha256":digest(self.i.bundle.base(arm)),"edits":[{"old":old,"new":new}]})
    def native(self):
        return self.envelope("I_NATIVE","","import ifcopenshell\nf=ifcopenshell.open('/input/input.ifc')\nf.write('/output/result.ifc')\n")
    def managed(self):
        base=self.i.bundle.base("D_MANAGED").decode()
        old=next(l for l in base.splitlines(keepends=True) if "<Wall " in l and 'height="2.8"' in l)
        return self.envelope("D_MANAGED",old,old.replace('height="2.8"','height="2.9"'))
    def visible_full(self):
        base=self.i.bundle.base("D_FULL").decode()
        old=next(l for l in base.splitlines(keepends=True) if "<Wall " in l and 'Name="s:' in l)
        return self.envelope("D_FULL",old,re.sub(r'Name="s:[^"]*"', 'Name="s:offline_fixture"',old,count=1))
    def hidden(self):
        base=self.i.bundle.base("D_FULL").decode()
        old=next(l for l in base.splitlines(keepends=True) if re.search(r'\bid="15"',l))
        return self.envelope("D_FULL",old,old.replace('GivenName="','GivenName="fixture_'))
    def body(self,arm,text,mode="normal"):
        n=138000;o=500
        return {"id":"resp_fixture_"+arm,"object":"response","model":w.p.MODEL,"status":"completed","service_tier":"default",
                "usage":{"input_tokens":n,"output_tokens":o,"total_tokens":n+o,"input_tokens_details":
                         {"cached_tokens":0,"cache_write_tokens":n,"cache_write_tokens_details":{"ttl_30m_tokens":0 if mode=="unpriced" else n,"ttl_12h_tokens":n if mode=="unpriced" else 0}},
                         "output_tokens_details":{"reasoning_tokens":200}},
                "output":[{"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":text}]}]}
    def handler(self,req):
        path=req.url.path;arm=self.wires[(path,w.d.render(json.loads(req.content)))]
        self.assertEqual(req.url.host,"api.openai.com");self.calls.append((arm,path))
        if path==w.d.COUNT_PATH:return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":160001 if self.mode=="overcap" else 138000})
        if self.mode=="timeout":raise httpx.ReadTimeout("intercepted timeout")
        text={"D_MANAGED":self.managed,"I_NATIVE":self.native,"D_FULL":self.visible_full}[arm]()
        return httpx.Response(200,json=self.body(arm,text,self.mode))
    def step(self,ledger):
        t=w.Transport(ledger)
        try:return w.collect_next(ledger,t)
        finally:t.close()
    def test_original_source_and_mask(self):
        m=w.frozen(self.i)
        self.assertEqual(m["protected_ids"],[1,15,16,31,233,2014])
        self.assertEqual(digest(self.i.source.read_bytes()),w.s.SOURCE_SHA)
        shared=[json.loads(x["input"])["shared"] for x in self.i.requests.values()]
        self.assertTrue(all(x==shared[0] for x in shared))
        self.assertEqual(self.i.views["full.xml"].count(b"WITHHELD metadata"),6)
        self.assertEqual(self.i.views["input.ifc"].count(b"WITHHELD metadata"),8)
        self.assertEqual(m["reserve_micro_total"],117000)
        # Exact visible D_FULL edit is admitted, hidden source text is not.
        rec=w.priced_receipt(self.i,"D_FULL",138000,json.dumps(self.body("D_FULL",self.visible_full())).encode())
        self.assertEqual(rec["status"],w.d.TERMINAL[0])
        rec=w.priced_receipt(self.i,"D_FULL",138000,json.dumps(self.body("D_FULL",self.hidden())).encode())
        self.assertEqual(rec["status"],w.d.TERMINAL[1])
        self.assertNotIn("final_sha256",rec)
    def test_wrong_or_missing_approval(self):
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.i,"0"*64)
        for kw in ({"authorize_masked_public_observation_transfer":False},{"max_token_cost_usd":"1.20"},
                   {"public_license_basis_and_metadata_limits_reviewed":False},{"manifest_sha256":"0"*64},
                   {"authorize_candidate_execution":True},{"approved_scope":"OWN_REF_TRANSPORT_144_SLOT_COLLECTION_ONLY"}):
            with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.i,self.approve(**kw))
        self.assertFalse((self.root/"run-claimed.json").exists());self.assertEqual(self.calls,[])
    def test_exact_six_sdk_requests_and_no_replay(self):
        sha=self.approve()
        for _ in range(3):result=self.step(w.Ledger(self.root,self.i,sha))
        self.assertEqual([r["state"] for r in result["rows"]],[w.d.TERMINAL[0]]*3)
        self.assertEqual(result["accounted_with_count_contingency_micro_usd"],93900)
        self.assertEqual(result["reserved_estimated_micro_usd"],0)
        self.assertEqual(self.calls,[(a,path) for a in w.s.ORDER for path in (w.d.COUNT_PATH,w.d.GEN_PATH)])
        self.step(w.Ledger(self.root,self.i,sha));self.assertEqual(len(self.calls),6)
    def test_overcap_stops_before_generation(self):
        self.mode="overcap";sha=self.approve();result=self.step(w.Ledger(self.root,self.i,sha))
        self.assertTrue(result["blocked"]);self.assertEqual(result["rows"][0]["state"],"UNKNOWN_COUNT")
        self.assertEqual(result["reserved_estimated_micro_usd"],117000)
        self.step(w.Ledger(self.root,self.i,sha));self.assertEqual(len(self.calls),1)
    def test_timeout_blocks_replay(self):
        self.mode="timeout";sha=self.approve();result=self.step(w.Ledger(self.root,self.i,sha))
        self.assertTrue(result["blocked"]);self.assertEqual(result["rows"][0]["state"],"UNKNOWN_GENERATION")
        self.assertEqual(result["reserved_estimated_micro_usd"],117000)
        self.step(w.Ledger(self.root,self.i,sha));self.assertEqual(len(self.calls),2)
    def test_unknown_cache_blocks(self):
        self.mode="unpriced";sha=self.approve();result=self.step(w.Ledger(self.root,self.i,sha))
        self.assertTrue(result["blocked"]);self.assertEqual(result["rows"][0]["state"],"UNKNOWN_GENERATION")
        self.assertEqual(result["reserved_estimated_micro_usd"],117000)
        self.assertEqual(len(self.calls),2)
if __name__=="__main__":unittest.main()
