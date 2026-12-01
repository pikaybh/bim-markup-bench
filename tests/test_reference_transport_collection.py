"""Intercepted SDK rehearsal and fail-closed receipts, no live access."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
import argparse,json,sqlite3,unittest
from collections import Counter
import httpx
from tools import reference_transport_collection as w
from tools import reference_transport_isolated_controls as c
from tools import exact_text_replacement_candidate as x
from tools.calibrate_own_crud_cohort import envelope
from src.runner.one_shot_text_transport import digest,TextSubmissionBlocked
from src.runner import own_pilot_live_collection as old_price

REPORT=w.f.f.ROOT/"reports/g3_reference_transport_mock_collection_20261201.json"

class Fixture:
    def __init__(self,inputs,mode="mixed"):
        self.i=inputs;self.mode=mode;self.calls=[]
        self.wires={}
        for slot,req in inputs.requests.items():
            for path,body in ((w.d.COUNT_PATH,w.p.count_request(req)),(w.d.GEN_PATH,req)):
                self.wires[(path,w.d.render(body))]=slot
        self.cases={v["id"]:v for v in w.f.cases()}
    def text(self,slot,*,wrong=False):
        e=self.i.entries[slot];arm=e["arm"];base=self.i.bundles[slot].base(arm)
        # Trusted mock fixture, not provider or model output.
        final=(c.previous.control_script(self.cases[e["task_id"]]) if arm=="I_NATIVE" else
               c.final_xml(self.cases[e["task_id"]],arm,base))
        t=e["transport"]
        if wrong:t="exact" if t=="line" else "line"
        return (envelope(arm,base,final) if t=="line" else x.envelope_for_control(arm,base,final)).decode()
    def reply(self,slot,mode):
        e=self.i.entries[slot]
        text=(self.text(slot) if mode=="valid" else self.text(slot,wrong=True) if mode=="wrong" else "invalid mock envelope")
        return {"id":"resp_duplicate" if self.mode=="duplicate" else "resp_"+slot.replace("/","_").replace("-","_"),
            "object":"response","model":w.p.MODEL,"status":"incomplete" if mode=="incomplete" else "completed",
            "service_tier":"default","usage":{"input_tokens":7000,"output_tokens":300,"total_tokens":7300,
                "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":6997,
                    "cache_write_tokens_details":{"ttl_30m_tokens":0 if self.mode=="unpriced" else 6997,
                        "ttl_12h_tokens":6997 if self.mode=="unpriced" else 0}},
                "output_tokens_details":{"reasoning_tokens":60}},
            "output":[{"type":"message","role":"assistant","status":"completed",
                "content":[{"type":"output_text","text":text}]}]}
    def __call__(self,req):
        path=req.url.path;body=json.loads(req.content)
        assert req.url.host=="api.openai.com" and req.method=="POST"
        slot=self.wires[(path,w.d.render(body))]
        self.calls.append((slot,path))
        if path==w.d.COUNT_PATH:
            if self.mode=="count_timeout":raise httpx.ReadTimeout("intercepted timeout")
            return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":20001 if self.mode=="overcap" else 7000})
        if self.mode=="timeout":raise httpx.ReadTimeout("intercepted timeout")
        if self.mode=="mixed":
            n=int(self.i.entries[slot]["task_id"].rsplit("-",1)[1])
            mode=("valid" if n<=6 else "wrong" if n<=9 else "invalid" if n<=11 else "incomplete")
        else:mode="valid" if self.mode=="valid" else "invalid"
        return httpx.Response(200,json=self.reply(slot,mode))

def full(inputs,path):
    fx=Fixture(inputs);tr=w.MockTransport(fx)
    try:
        l=w.Ledger(path,inputs)
        initial=l.snapshot()
        assert initial["held_hypothetical_micro_usd"]==1080000
        for n,slot in enumerate(inputs.order,1):
            if n in (49,97):l=w.Ledger(path,inputs)
            s=w.rehearse_next(l,tr)
            assert not s["blocked"],(slot,s["rows"][n-1]["state"])
            if n%12==0:print("REHEARSAL",n,"/144",flush=True)
        s=w.Ledger(path,inputs).snapshot()
        assert len(s["count_artifacts"])==len(s["response_artifacts"])==144
        assert s["held_hypothetical_micro_usd"]==0
        assert s["accounted_hypothetical_micro_usd"]==144*1725
        assert not s["evaluation_artifacts"]
        assert fx.calls==[(slot,path) for slot in inputs.order for path in (w.d.COUNT_PATH,w.d.GEN_PATH)]
        counts=Counter(r["state"] for r in s["rows"])
        assert counts=={w.d.TERMINAL[0]:72,w.d.TERMINAL[1]:60,w.d.TERMINAL[2]:12},counts
        for r in s["rows"]:
            e=inputs.entries[r["arm"]]
            n=int(e["task_id"].rsplit("-",1)[1])
            expected=w.d.TERMINAL[0] if n<=6 else w.d.TERMINAL[1] if n<=11 else w.d.TERMINAL[2]
            assert r["state"]==expected
            assert (r["receipt"].get("final_sha256") is not None)==(expected==w.d.TERMINAL[0])
        w.rehearse_next(l,tr);assert len(fx.calls)==288
        return {"status":"ALL_144_MOCK_SLOTS_SETTLED","manifest_sha256":w.PIN,"controls_sha256":w.CONTROL_PIN,
            "intercepted_http_calls":288,"count_calls":144,"generation_calls":144,"terminal_states":dict(counts),
            "hypothetical_accounted_micro_usd":s["accounted_hypothetical_micro_usd"],"remaining_reserve_micro_usd":0,
            "reopened_after_slots":[48,96,144],"real_provider_calls":0,"actual_provider_charge_usd":None,
            "candidate_execution_authorized":False,"official_tasks_scored":0,
            "mock_submission_policy":"6 valid tasks, 3 wrong transport, 2 malformed, 1 incomplete",
            "slot_receipts":s["rows"],"count_artifacts":s["count_artifacts"],"response_artifacts":s["response_artifacts"]}
    finally:tr.close()

class CollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=TemporaryDirectory();cls.addClassCleanup(t.cleanup);cls.i=w.Inputs(Path(t.name))
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.path=Path(t.name)/"mock.sqlite3"
    def tr(self,mode):
        fx=Fixture(self.i,mode);tr=w.MockTransport(fx);self.addCleanup(tr.close);return fx,tr
    def test_price_parity_line_and_exact(self):
        fx=Fixture(self.i)
        for slot in self.i.order[:12]:
            e=self.i.entries[slot];body=json.dumps(fx.reply(slot,"valid")).encode()
            row=w.priced_receipt(self.i,slot,7000,body)
            self.assertEqual(row["status"],w.d.TERMINAL[0])
            if e["transport"]=="line":
                old=old_price.priced_receipt(self.i.bundles[slot],e["arm"],7000,body,source=self.i.sources[slot])
                self.assertEqual(old,row)
            wrong=w.priced_receipt(self.i,slot,7000,json.dumps(fx.reply(slot,"wrong")).encode())
            self.assertEqual(wrong["status"],w.d.TERMINAL[1])
            self.assertEqual(row["estimated_total_with_count_contingency_micro_usd"],1725)
    def test_unknown_generation_no_replay(self):
        fx,tr=self.tr("timeout");s=w.rehearse_next(w.Ledger(self.path,self.i),tr)
        self.assertTrue(s["blocked"]);self.assertEqual(s["rows"][0]["state"],"UNKNOWN_GENERATION")
        self.assertEqual(s["held_hypothetical_micro_usd"],1080000)
        w.rehearse_next(w.Ledger(self.path,self.i),tr);self.assertEqual(len(fx.calls),2)
    def test_count_overcap_no_generation(self):
        fx,tr=self.tr("overcap");s=w.rehearse_next(w.Ledger(self.path,self.i),tr)
        self.assertEqual(s["rows"][0]["state"],"UNKNOWN_COUNT");self.assertEqual(len(fx.calls),1)
    def test_unpriced_cache_blocks(self):
        fx,tr=self.tr("unpriced");s=w.rehearse_next(w.Ledger(self.path,self.i),tr)
        self.assertTrue(s["blocked"]);self.assertEqual(s["rows"][0]["state"],"UNKNOWN_GENERATION")
    def test_duplicate_and_receipt_tamper(self):
        fx,tr=self.tr("duplicate");l=w.Ledger(self.path,self.i)
        w.rehearse_next(l,tr);s=w.rehearse_next(l,tr)
        self.assertTrue(s["blocked"]);self.assertEqual(s["rows"][1]["state"],"UNKNOWN_GENERATION")
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE slots SET receipt='{}' WHERE ordinal=0");db.commit()
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.path,self.i)
    def test_inflight_reopen_and_wrong_transport(self):
        l=w.Ledger(self.path,self.i)
        with self.assertRaises(TextSubmissionBlocked):w.rehearse_next(l,object())
        l.claim(self.i.order[0],"COUNT")
        fx,tr=self.tr("valid");s=w.rehearse_next(w.Ledger(self.path,self.i),tr)
        self.assertTrue(s["blocked"]);self.assertEqual(fx.calls,[])
    def test_request_and_source_drift(self):
        l=w.Ledger(self.path,self.i);slot=self.i.order[0];req=self.i.requests[slot]
        before=req["input"];req["input"]=before+" "
        try:
            with self.assertRaises(TextSubmissionBlocked):l.claim(slot,"COUNT")
        finally:req["input"]=before
        src=self.i.sources[slot];before=src.read_bytes();src.write_bytes(before+b" ")
        try:
            with self.assertRaises(TextSubmissionBlocked):l.claim(slot,"COUNT")
        finally:src.write_bytes(before)
        self.assertEqual(l.snapshot()["rows"][0]["state"],"RESERVED_UNSENT")
    def test_raw_artifact_tamper(self):
        fx,tr=self.tr("valid");w.rehearse_next(w.Ledger(self.path,self.i),tr)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("UPDATE response_artifacts SET body=?",(b'{}',));db.commit()
        with self.assertRaises(TextSubmissionBlocked):w.Ledger(self.path,self.i)
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("--full",action="store_true");args=ap.parse_args()
    if args.full:
        with TemporaryDirectory() as t,TemporaryDirectory() as u:
            r=full(w.Inputs(Path(t)),Path(u)/"mock.sqlite3")
        raw=(json.dumps(r,sort_keys=True,indent=2)+"\n").encode()
        with REPORT.open("xb") as h:h.write(raw)
        print("REPORT_SHA256",digest(raw),flush=True)
        print("MOCK_144_COMPLETE",r["terminal_states"],flush=True)
    else:unittest.main(argv=["test"])
