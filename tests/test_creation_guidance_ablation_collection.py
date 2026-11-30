"""36-slot offline receipt rehearsal, not actual provider or model tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import json,sqlite3,unittest
import httpx
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner.one_shot_text_transport import TextSubmissionBlocked
from tools import creation_guidance_ablation_collection as w


class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=TemporaryDirectory();cls.addClassCleanup(t.cleanup)
        cls.inputs=w.Inputs(Path(t.name))

    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.path=Path(t.name)/"rehearsal.sqlite3"
        self.calls=[]

    def transport(self,mode="normal"):
        def handler(req):
            body=json.loads(req.content);path=req.url.path
            slot=next(k for k,v in self.inputs.requests.items()
                      if body==(p.count_request(v) if path==d.COUNT_PATH else v))
            self.calls.append((slot,path))
            if path==d.COUNT_PATH:
                return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":7000})
            if mode=="timeout":raise httpx.ReadTimeout("mock timeout")
            ident="resp_duplicate" if mode=="duplicate" else "resp_"+slot.replace("/","_").replace("-","_")
            return httpx.Response(200,json={"id":ident,"object":"response","model":p.MODEL,
                "status":"completed","service_tier":"default",
                "usage":{"input_tokens":7000,"output_tokens":300,"total_tokens":7300,
                    "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":6997,
                        "cache_write_tokens_details":{"ttl_30m_tokens":0 if mode=="unpriced" else 6997,"ttl_12h_tokens":6997 if mode=="unpriced" else 0}},
                    "output_tokens_details":{"reasoning_tokens":60}},
                "output":[{"type":"message","role":"assistant","status":"completed",
                    "content":[{"type":"output_text","text":self.valid_text(slot) if mode=="valid" else "intentionally invalid mock submission"}]}]})
        tr=w.MockTransport(handler);self.addCleanup(tr.close);return tr

    def test_full_roster_and_reopen(self):
        tr=self.transport()
        l=w.Ledger(self.path,self.inputs)
        self.assertEqual(l.snapshot()["held_hypothetical_micro_usd"],270000)
        for _ in self.inputs.order:
            l=w.Ledger(self.path,self.inputs)
            s=w.rehearse_next(l,tr)
            self.assertFalse(s["blocked"])
        self.assertEqual(self.calls,[(slot,path) for slot in self.inputs.order
                                    for path in (d.COUNT_PATH,d.GEN_PATH)])
        self.assertEqual(len(s["response_artifacts"]),36)
        self.assertEqual(len(s["count_artifacts"]),36)
        self.assertEqual(s["held_hypothetical_micro_usd"],0)
        self.assertEqual(s["accounted_hypothetical_micro_usd"],36*1725)
        self.assertTrue(all(x["state"]==d.TERMINAL[1] for x in s["rows"]))
        self.assertEqual(s["real_provider_calls"],0)
        self.assertFalse(s["model_launch_allowed"])
        self.assertEqual(s["evaluation_artifacts"],[])
        w.rehearse_next(w.Ledger(self.path,self.inputs),tr)
        self.assertEqual(len(self.calls),72)

    def test_timeout_halts_reopen(self):
        tr=self.transport("timeout")
        s=w.rehearse_next(w.Ledger(self.path,self.inputs),tr)
        self.assertTrue(s["blocked"])
        self.assertEqual(s["rows"][0]["state"],"UNKNOWN_GENERATION")
        self.assertEqual(s["held_hypothetical_micro_usd"],270000)
        w.rehearse_next(w.Ledger(self.path,self.inputs),tr)
        self.assertEqual(len(self.calls),2)

    def test_duplicate_and_tamper(self):
        tr=self.transport("duplicate");l=w.Ledger(self.path,self.inputs)
        w.rehearse_next(l,tr)
        s=w.rehearse_next(l,tr)
        self.assertTrue(s["blocked"])
        self.assertEqual(s["rows"][1]["state"],"UNKNOWN_GENERATION")
        with closing(sqlite3.connect(self.path)) as c:
            c.execute("UPDATE slots SET receipt='{}' WHERE ordinal=0");c.commit()
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.path,self.inputs)

    def test_wrong_transport_and_inflight(self):
        l=w.Ledger(self.path,self.inputs)
        with self.assertRaises(TextSubmissionBlocked):w.rehearse_next(l,object())
        l.claim(self.inputs.order[0],"COUNT")
        tr=self.transport()
        self.assertTrue(w.rehearse_next(w.Ledger(self.path,self.inputs),tr)["blocked"])
        self.assertEqual(self.calls,[])

    def test_request_and_source_drift(self):
        l=w.Ledger(self.path,self.inputs)
        slot=self.inputs.order[0];req=self.inputs.requests[slot]
        old=req["input"];req["input"]=old+" "
        try:
            with self.assertRaises(TextSubmissionBlocked):l.claim(slot,"COUNT")
        finally:req["input"]=old
        src=self.inputs.sources[slot];raw=src.read_bytes()
        src.write_bytes(raw+b" ")
        try:
            with self.assertRaises(TextSubmissionBlocked):l.claim(slot,"COUNT")
        finally:src.write_bytes(raw)
        self.assertEqual(l.snapshot()["rows"][0]["state"],"RESERVED_UNSENT")



    def valid_text(self,slot):
        from lxml import etree
        from tools.calibrate_own_crud_cohort import envelope,xml
        from tools.own_crud_cohort_candidate import guid
        from tests.test_object_graph_crud_controls import authored_wall
        from src.direct_markup.document_edit_candidate import editable_document
        from src.runtime.managed_projected_state import Q as MQ
        task,_,arm=slot.split("/")
        case=next(c for c in w.a.cases() if c["id"]==task)
        b=self.inputs.bundles[slot]
        base=b.base(arm)
        if arm=="D_FULL":
            raw,_=authored_wall(base,guid(case,"new-wall"),**case["create"])
            final=editable_document(arm,raw)
        elif arm=="D_MANAGED":
            root=etree.fromstring(base);els=root.find(MQ+"Elements")
            x,y,z=case["create"]["origin"]
            etree.SubElement(els,MQ+"Wall",id="new_wall",level=els[0].get("level"),
                x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),
                y2=str(y),z2=str(z),height=str(case["create"]["height"]),
                thickness=str(case["create"]["thickness"]))
            final=editable_document(arm,xml(root))
        else:
            # Syntax/admission only: deliberately no claimed task completion.
            final=b'import ifcopenshell\nf=ifcopenshell.open("/input/input.ifc")\nf.write("/output/result.ifc")\n'
        return envelope(arm,base,final).decode()

    def test_six_cells_valid_text_not_execution(self):
        tr=self.transport("valid");l=w.Ledger(self.path,self.inputs)
        for _ in range(6):s=w.rehearse_next(l,tr)
        self.assertTrue(all(r["state"]==d.TERMINAL[0] and
                           r["receipt"]["final_sha256"] for r in s["rows"][:6]))
        self.assertEqual(len(self.calls),12)
        self.assertEqual(s["evaluation_artifacts"],[])
        self.assertFalse(s["native_execution_authorized"])
        self.assertEqual(s["real_provider_calls"],0)

    def test_unpriced_cache_halts(self):
        tr=self.transport("unpriced")
        s=w.rehearse_next(w.Ledger(self.path,self.inputs),tr)
        self.assertTrue(s["blocked"])
        self.assertEqual(s["rows"][0]["state"],"UNKNOWN_GENERATION")
        self.assertEqual(s["held_hypothetical_micro_usd"],270000)
        w.rehearse_next(w.Ledger(self.path,self.inputs),tr)
        self.assertEqual(len(self.calls),2)


if __name__=="__main__":unittest.main()
