"""Nine-slot durable collection with intercepted SDK HTTP only."""
from contextlib import closing
from datetime import datetime,timezone,timedelta
import json,os,sqlite3,uuid
import ifcopenshell
from lxml import etree
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import httpx
from src.runner import own_crud_live_collection as w
from src.runner import own_pilot_live_collection as live
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest
from tools.calibrate_own_crud_cohort import envelope,delete_xml,xml
from src.direct_markup.document_edit_candidate import editable_document
from src.runtime.managed_projected_state import Q as MQ
from tests.test_object_graph_crud_controls import authored_wall
from src.runner.own_crud_isolated_worker import CONTROLS

class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.inputs=w.Inputs(Path(cls.tmp.name))
        cls.inputs.verify()

    def setUp(self):
        self.tmp2=TemporaryDirectory()
        self.addCleanup(self.tmp2.cleanup)
        env=patch.dict(os.environ,{"LOCALAPPDATA":self.tmp2.name})
        env.start();self.addCleanup(env.stop)
        creds=patch.object(live,"configured_credentials",return_value={"model":p.MODEL,
                    "api_key":"offline-test-only","organization":None,"project":None})
        creds.start();self.addCleanup(creds.stop)
        self.root=w.local_root();self.root.mkdir()
        now=datetime.now(timezone.utc)
        fmt=lambda t:t.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.data={"protocol_id":w.PROTOCOL,"manifest_sha256":w.PROPOSAL_SHA,"cohort_sha256":w.PIN,
            "model":p.MODEL,"max_token_cost_usd":"0.075","approved_scope":"OWN_CRUD_NINE_SLOT_COLLECTION_ONLY",
            "cache_policy":live.CACHE_POLICY,"authorize_collection":True,"authorize_own_source_transfer":True,
            "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,"authorize_candidate_execution":False,
            "operator":"OFFLINE_FIXTURE_ONLY","approved_at_utc":fmt(now-timedelta(minutes=1)),
            "expires_at_utc":fmt(now+timedelta(hours=1)),"organization":None,"project":None}
    def approve(self,**kw):
        raw=d.render(self.data|kw).encode()
        (self.root/"approval.json").write_bytes(raw)
        return digest(raw)
    def xml_control(self,slot):
        task,arm=slot.split("/")
        case=next(x for x in w.CASES if x["id"]==task)
        b=self.inputs.bundles[slot]
        f=ifcopenshell.open(str(self.inputs.sources[slot]))
        target=next((x for x in f.by_type("IfcWall") if x.Name==case.get("target")),None)
        root=etree.fromstring(b.base(arm))
        op=case["operation"]
        if arm=="D_FULL":
            if op=="CREATE_WALL":
                guid=ifcopenshell.guid.compress(uuid.uuid5(uuid.UUID("9218e3de-9b55-4960-b9b0-e4dddf796ebd"),
                         f"bim-markup-v0.1:{b.source_sha}:IfcWall:new_wall").hex)
                raw,_=authored_wall(b.base(arm),guid,**case["create"])
            elif op=="DELETE_WALL":raw=delete_xml(b.base(arm),target.GlobalId)
            else:
                node=next(n for n in root[0] if n.get("GlobalId")=="s:"+target.GlobalId)
                node.set("extrusionDepth",repr(case["height"]));raw=xml(root)
        else:
            elements=root.find(MQ+"Elements")
            if op=="CREATE_WALL":
                x,y,z=case["create"]["origin"]
                etree.SubElement(elements,MQ+"Wall",id="new_wall",level=elements[0].get("level"),
                   x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),y2=str(y),z2=str(z),
                   height=str(case["create"]["height"]),thickness=str(case["create"]["thickness"]))
            else:
                node=next(n for n in elements if n.get("ifcGuid")==target.GlobalId)
                if op=="DELETE_WALL":elements.remove(node)
                else:node.set("height",str(case["height"]))
            raw=xml(root)
        return envelope(arm,b.base(arm),editable_document(arm,raw)).decode()

    def mock(self,mode="ok"):
        calls=[]
        def handler(req):
            body=json.loads(req.content);path=req.url.path
            slot=next(k for k,v in self.inputs.requests.items() if body==(p.count_request(v) if path==d.COUNT_PATH else v))
            calls.append((slot,path))
            if path==d.COUNT_PATH:return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":7000})
            task,a=slot.split("/")
            if mode=="timeout":raise httpx.ReadTimeout("offline only")
            if a=="I_NATIVE":
                text=envelope(a,self.inputs.bundles[slot].base(a),CONTROLS[task]).decode()
            elif mode=="all_valid":
                text=self.xml_control(slot)
            else:
                # Intentionally malformed output on XML arms: known usage must
                # settle and continue, never silently skip failed attempts.
                text="not an edit envelope"
            id="resp_"+slot.replace("/","_").replace("-","_")
            if mode=="duplicate":id="resp_duplicate"
            usage={"input_tokens":7000,"output_tokens":300,"total_tokens":7300,
                   "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":6997,
                     "cache_write_tokens_details":{"ttl_30m_tokens":6997,"ttl_12h_tokens":0}},
                   "output_tokens_details":{"reasoning_tokens":60}}
            if mode=="unknown":usage["input_tokens_details"]["cache_write_tokens_details"]={"ttl_30m_tokens":0,"ttl_12h_tokens":6997}
            return httpx.Response(200,json={"id":id,"object":"response","model":p.MODEL,
                   "status":"completed","service_tier":"default","usage":usage,
                   "output":[{"type":"message","role":"assistant","status":"completed",
                              "content":[{"type":"output_text","text":text}]}]})
        return patch.object(w.Transport,"_make_http_client",side_effect=lambda **kw:httpx.Client(transport=httpx.MockTransport(handler),**kw)),calls
    def test_no_approval_and_wrong_scope(self):
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.inputs,"0"*64)
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.root,self.inputs,self.approve(max_token_cost_usd="0.02"))
        self.assertFalse((self.root/"collection.sqlite3").exists())
    def test_nine_slots_and_global_budget(self):
        sha=self.approve();mock,calls=self.mock()
        with mock:
            for slot in self.inputs.order:
                l=w.Ledger(self.root,self.inputs,sha);tr=w.Transport(l)
                try:s=w.collect_next(l,tr)
                finally:tr.close()
                self.assertFalse(s["blocked"])
            self.assertEqual(calls,[(slot,path) for slot in self.inputs.order for path in (d.COUNT_PATH,d.GEN_PATH)])
            self.assertEqual(len(s["response_artifacts"]),9)
            self.assertEqual(len(s["count_artifacts"]),9)
            self.assertEqual(s["reserved_estimated_micro_usd"],0)
            self.assertEqual(s["accounted_with_count_contingency_micro_usd"],15525)
            self.assertEqual(sum(r["state"]==d.TERMINAL[0] for r in s["rows"]),3)
            self.assertEqual(s["potential_generation_attempts"],9)
            self.assertEqual(s["evaluation_artifacts"],[])
            l=w.Ledger(self.root,self.inputs,sha);tr=w.Transport(l)
            try:w.collect_next(l,tr)
            finally:tr.close()
            self.assertEqual(len(calls),18)
    def test_all_nine_valid_submissions_bound_to_new_source(self):
        sha=self.approve();mock,calls=self.mock("all_valid")
        with mock:
            l=w.Ledger(self.root,self.inputs,sha);tr=w.Transport(l)
            try:
                for _ in self.inputs.order:s=w.collect_next(l,tr)
            finally:tr.close()
        self.assertEqual(len(calls),18)
        self.assertTrue(all(r["state"]==d.TERMINAL[0] for r in s["rows"]))
        self.assertTrue(all(r["receipt"]["final_sha256"] for r in s["rows"]))
        self.assertEqual(s["potential_generation_attempts"],9)
        self.assertEqual(s["evaluation_artifacts"],[])

    def test_inflight_reopen_no_dispatch(self):
        sha=self.approve();l=w.Ledger(self.root,self.inputs,sha)
        l.claim(self.inputs.order[0],"COUNT")
        l=w.Ledger(self.root,self.inputs,sha)
        mock,calls=self.mock()
        with mock:
            tr=w.Transport(l)
            try:s=w.collect_next(l,tr)
            finally:tr.close()
        self.assertTrue(s["blocked"]);self.assertEqual(calls,[])
        self.assertEqual(s["reserved_estimated_micro_usd"],67500)
    def test_unknown_and_duplicate_halt(self):
        for mode in ("unknown","timeout","duplicate"):
            with self.subTest(mode=mode),TemporaryDirectory() as t,patch.dict(os.environ,{"LOCALAPPDATA":t}):
                self.root=w.local_root();self.root.mkdir();sha=self.approve()
                l=w.Ledger(self.root,self.inputs,sha);mock,calls=self.mock(mode)
                with mock:
                    tr=w.Transport(l)
                    try:
                        s=w.collect_next(l,tr)
                        if mode=="duplicate":s=w.collect_next(l,tr)
                        self.assertTrue(s["blocked"])
                        self.assertEqual(s["rows"][1 if mode=="duplicate" else 0]["state"],"UNKNOWN_GENERATION")
                        n=len(calls);w.collect_next(l,tr);self.assertEqual(len(calls),n)
                    finally:tr.close()
    def test_tampered_receipt_detected(self):
        sha=self.approve();l=w.Ledger(self.root,self.inputs,sha);mock,_=self.mock()
        with mock:
            tr=w.Transport(l)
            try:w.collect_next(l,tr)
            finally:tr.close()
        with closing(sqlite3.connect(l.path)) as c:
            c.execute("UPDATE slots SET accounted_micro=0 WHERE ordinal=0");c.commit()
        with self.assertRaises(TextSubmissionBlocked):l.snapshot()
    def test_source_or_proposal_drift(self):
        with patch.object(w,"PROPOSAL_SHA","0"*64):
            with self.assertRaises(TextSubmissionBlocked):self.inputs.verify()

if __name__=="__main__":unittest.main()
