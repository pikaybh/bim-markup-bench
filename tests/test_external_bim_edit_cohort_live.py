"""Cohort tests: exact SDK wire interception only, no paid request or execution."""
import json,os,unittest
from datetime import datetime,timezone,timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
import httpx
from tools import external_bim_edit_cohort_live as w
from src.runner.one_shot_text_transport import TextSubmissionBlocked

class CohortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.i=w.Inputs()
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        e=patch.dict(os.environ,{"LOCALAPPDATA":t.name});e.start();self.addCleanup(e.stop)
        self.cfg={"model":w.p.MODEL,"api_key":"offline-fixture-only","organization":None,"project":None}
        c=patch.object(w.live,"configured_credentials",return_value=self.cfg);c.start();self.addCleanup(c.stop)
        self.root=w.local_root();self.root.mkdir()
        now=datetime.now(timezone.utc);fmt=lambda x:x.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.ap={"protocol_id":w.PROTOCOL,"screen_sha256":w.SCREEN_SHA,
                 "publisher_identity_sha256":w.RIGHTS_SHA,"model":w.p.MODEL,
                 "approved_scope":"11_PUBLIC_BIM_EDIT_TASKS_33_SLOT_COLLECTION_ONLY",
                 "max_token_cost_usd":"2.30","rates_per_million":w.old.RATES,
                 "cache_policy":w.live.CACHE_POLICY,"authorize_collection":True,
                 "authorize_masked_public_observation_transfer":True,
                 "public_license_basis_and_metadata_limits_reviewed":True,
                 "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,
                 "authorize_candidate_execution":False,"operator":"OFFLINE_FIXTURE_ONLY",
                 "approved_at_utc":fmt(now-timedelta(minutes=1)),
                 "expires_at_utc":fmt(now+timedelta(hours=1)),"organization":None,"project":None}
        self.calls=[];self.mode="normal"
        self.wires={(path,w.d.render(body)):a for a,r in self.i.requests.items()
                    for path,body in ((w.d.COUNT_PATH,w.p.count_request(r)),(w.d.GEN_PATH,r))}
        p=patch.object(w.Transport,"_make_http_client",side_effect=lambda **kw:httpx.Client(
            transport=httpx.MockTransport(self.handler),**kw))
        p.start();self.addCleanup(p.stop)
    def approve(self,**kw):
        raw=w.d.render(self.ap|kw).encode();(self.root/"approval.json").write_bytes(raw);return w.digest(raw)
    def handler(self,req):
        path=req.url.path;slot=self.wires[(path,w.d.render(json.loads(req.content)))]
        self.assertEqual(req.url.host,"api.openai.com")
        self.calls.append((slot,path));n=200000;o=500
        if path==w.d.COUNT_PATH:
            return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":260001 if self.mode=="overcap" else n})
        arm=slot.rsplit("/",1)[1]
        text="invalid fixture, not a model response"
        if arm=="I_NATIVE":
            text=w.d.render({"filename":"solution.py","base_sha256":w.digest(b""),"edits":[{"old":"","new":"import ifcopenshell\nf=ifcopenshell.open('/input/input.ifc')\nf.write('/output/result.ifc')\n"}]})
        return httpx.Response(200,json={"id":"resp_fixture_"+slot.replace("/","_").replace("-","_"),
            "object":"response","model":w.p.MODEL,"status":"completed","service_tier":"default",
            "usage":{"input_tokens":n,"output_tokens":o,"total_tokens":n+o,
             "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":n,"cache_write_tokens_details":{"ttl_30m_tokens":n,"ttl_12h_tokens":0}},
             "output_tokens_details":{"reasoning_tokens":200}},
            "output":[{"type":"message","role":"assistant","status":"completed","content":[{"type":"output_text","text":text}]}]})
    def step(self,l):
        tr=w.Transport(l)
        try:return w.collect_next(l,tr)
        finally:tr.close()
    def test_roster_and_denial(self):
        self.assertEqual(len(self.i.order),33)
        self.assertEqual(len(self.i.tasks),11)
        self.assertNotIn(w.s.TASK,{x["task_id"] for x in self.i.tasks})
        self.assertEqual(w.RESERVE*33,2029500)
        for changes in (None,{"max_token_cost_usd":"0.15"},{"authorize_masked_public_observation_transfer":False},
                        {"approved_scope":"ONE_PUBLIC_BIM_EDIT_TASK_THREE_ARM_COLLECTION_ONLY"},
                        {"authorize_candidate_execution":True},{"publisher_identity_sha256":"0"*64}):
            sha="0"*64 if changes is None else self.approve(**changes)
            with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.i,sha)
        self.assertFalse((self.root/"run-claimed.json").exists());self.assertEqual(self.calls,[])
    def test_cross_task_wire_order_reopen_and_cap(self):
        sha=self.approve();l=w.Ledger(self.root,self.i,sha);q=l.snapshot()
        self.assertEqual(q["reserved_estimated_micro_usd"],2029500)
        # Four slots cross the first source boundary; the next count exceeds the cap.
        for n in range(4):
            if n==3:l=w.Ledger(self.root,self.i,sha)
            q=self.step(l);self.assertFalse(q["blocked"])
        self.assertEqual(self.calls,[(a,path) for a in self.i.order[:4] for path in (w.d.COUNT_PATH,w.d.GEN_PATH)])
        self.assertEqual(q["accounted_with_count_contingency_micro_usd"],4*45250)
        self.assertEqual(q["reserved_estimated_micro_usd"],29*w.RESERVE)
        self.assertEqual([r["state"] for r in q["rows"][:4]],
                         [w.d.TERMINAL[1],w.d.TERMINAL[0],w.d.TERMINAL[1],w.d.TERMINAL[0]])
        self.mode="overcap";q=self.step(l)
        self.assertTrue(q["blocked"]);self.assertEqual(q["rows"][4]["state"],"UNKNOWN_COUNT")
        self.assertEqual(q["reserved_estimated_micro_usd"],29*w.RESERVE)
        q=self.step(w.Ledger(self.root,self.i,sha))
        self.assertTrue(q["blocked"]);self.assertEqual(len(self.calls),9)
        self.assertFalse(q["evaluation_artifacts"])
if __name__=="__main__":unittest.main()
