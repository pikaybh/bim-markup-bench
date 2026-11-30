"""Actual SDK serialization over mock HTTP; no external connections."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from concurrent.futures import ThreadPoolExecutor

import httpx
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import TextSubmissionBlocked


class DurableTransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle=own.prepare()
        cls.answers=own.developer_submissions(cls.bundle)
        cls.reqs,_=d.frozen_requests(cls.bundle)

    def fixture(self,mode="ok",count=12000):
        calls=[]
        def handler(req):
            body=json.loads(req.content)
            self.assertEqual(req.method,"POST")
            self.assertEqual(req.url.host,"api.openai.com")
            path=req.url.path
            matches=[a for a in p.ORDER if body==(p.count_request(self.reqs[a]) if path==d.COUNT_PATH else self.reqs[a])]
            self.assertEqual(len(matches),1,(path,list(body)))
            arm=matches[0]
            calls.append((arm,path))
            if mode=="count_timeout" and path==d.COUNT_PATH:
                raise httpx.ReadTimeout("fixture")
            if path==d.COUNT_PATH:
                value=str(count) if mode=="count_string" else True if mode=="count_bool" else count
                return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":value})
            self.assertEqual(path,d.GEN_PATH)
            if mode=="timeout":raise httpx.ReadTimeout("fixture")
            if mode=="503":return httpx.Response(503,json={"error":{"message":"fixture"}})
            response={"id":"resp_fixture_"+arm,"object":"response","created_at":1796027550,
                      "model":p.MODEL,"status":"completed","parallel_tool_calls":False,
                      "service_tier":"default",
                      "tool_choice":"none","tools":[],"error":None,"incomplete_details":None,
                      "instructions":None,"metadata":{},"temperature":1.0,"top_p":1.0,
                      "output":[{"type":"message","id":"msg_fixture","role":"assistant",
                                 "status":"completed","content":[{"type":"output_text",
                                 "annotations":[],"text":self.answers[arm].decode()}]}],
                      "usage":{"input_tokens":count,"output_tokens":400,
                               "total_tokens":count+400,
                               "input_tokens_details":{"cached_tokens":0},
                               "output_tokens_details":{"reasoning_tokens":100}}}
            if mode=="wrong_count":response["usage"].update(input_tokens=count+1,total_tokens=count+401)
            if mode=="overrun":response["usage"].update(output_tokens=50000,total_tokens=count+50000)
            if mode=="missing_usage":response["usage"]=None
            if mode=="usage_string":response["usage"]["input_tokens"]=str(count)
            if mode=="wrong_tier":response["service_tier"]="priority"
            if mode=="invalid_text":response["output"][0]["content"][0]["text"]="{}"
            if mode=="duplicate":response["id"]="resp_fixture_same"
            return httpx.Response(200,json=response)
        return d.MockSDKTransport(handler),calls

    def test_all_three_real_sdk_requests_and_persistence(self):
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3"
            tr,calls=self.fixture()
            try:
                for a in p.ORDER:
                    l=d.Ledger(path,self.bundle)
                    r=d.rehearse_next(l,tr)
                    row=next(x for x in r["rows"] if x["arm"]==a)
                    self.assertIn(row["state"],d.TERMINAL)
                    self.assertEqual(row["state"],d.TERMINAL[0])
                r=d.rehearse_next(d.Ledger(path,self.bundle),tr)
                self.assertEqual(calls,[(a,path) for a in p.ORDER for path in (d.COUNT_PATH,d.GEN_PATH)])
                self.assertEqual(r["held_hypothetical_micro_usd"],0)
                self.assertEqual(r["accounted_hypothetical_micro_usd"],32400)
                self.assertEqual(r["real_provider_calls"],0)
                self.assertFalse(r["model_launch_allowed"])
                self.assertFalse(r["native_execution_authorized"])
            finally:tr.close()

    def test_failure_cases_no_retry_or_subsequent_dispatch(self):
        for mode,count,expected,n in (
            ("count_timeout",12000,"UNKNOWN_COUNT",1),
            ("ok",20001,"UNKNOWN_COUNT",1),
            ("count_string",12000,"UNKNOWN_COUNT",1),
            ("count_bool",12000,"UNKNOWN_COUNT",1),
            ("timeout",12000,"UNKNOWN_GENERATION",2),
            ("503",12000,"UNKNOWN_GENERATION",2),
            ("missing_usage",12000,"UNKNOWN_GENERATION",2),
            ("usage_string",12000,"UNKNOWN_GENERATION",2),
            ("wrong_tier",12000,"UNKNOWN_GENERATION",2),
            ("wrong_count",12000,"UNKNOWN_GENERATION",2),
            ("overrun",12000,"UNKNOWN_GENERATION",2)):
            with self.subTest(mode=mode,count=count),TemporaryDirectory() as t:
                path=Path(t)/"run.sqlite3"
                tr,calls=self.fixture(mode,count)
                try:
                    r=d.rehearse_next(d.Ledger(path,self.bundle),tr)
                    self.assertEqual(r["rows"][0]["state"],expected)
                    self.assertTrue(r["blocked"])
                    self.assertGreaterEqual(r["held_hypothetical_micro_usd"],126000)
                    r=d.rehearse_next(d.Ledger(path,self.bundle),tr)
                    self.assertEqual(len(calls),n)
                    if mode=="overrun":
                        self.assertGreater(r["held_hypothetical_micro_usd"],d.CAP_MICRO)
                finally:tr.close()

    def test_process_loss_in_each_stage_and_count_ready_resume(self):
        for stage in ("COUNT","GENERATION"):
            with self.subTest(stage=stage),TemporaryDirectory() as t:
                path=Path(t)/"run.sqlite3";l=d.Ledger(path,self.bundle)
                a=p.ORDER[0]
                l.claim(a,"COUNT")
                if stage=="GENERATION":
                    l.settle_count(a,12000);l.claim(a,stage)
                reopened=d.Ledger(path,self.bundle)
                self.assertTrue(reopened.snapshot()["blocked"])
                with self.assertRaises(TextSubmissionBlocked):reopened.unknown(a,stage)
                tr,calls=self.fixture()
                try:
                    d.rehearse_next(reopened,tr)
                    self.assertEqual(calls,[])
                finally:tr.close()
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3";l=d.Ledger(path,self.bundle)
            a=p.ORDER[0];l.claim(a,"COUNT");l.settle_count(a,12000)
            tr,calls=self.fixture()
            try:
                r=d.rehearse_next(d.Ledger(path,self.bundle),tr)
                self.assertEqual(calls,[(a,d.GEN_PATH)])
                self.assertEqual(r["rows"][0]["state"],d.TERMINAL[0])
            finally:tr.close()

    def test_real_subprocess_exit_after_committed_claim(self):
        import subprocess,sys
        child_code = (
            "import os,sys; from src.runner import own_pilot_durable_transport as d; "
            "from src.runner import own_common_runner as own; "
            "from src.runner import own_pilot_protocol_candidate as p; "
            "l=d.Ledger(sys.argv[1],own.prepare()); a=p.ORDER[0]; "
            "l.claim(a,'COUNT'); "
            "exec(\"l.settle_count(a,12000); l.claim(a,'GENERATION')\" if "
            "sys.argv[2]=='GENERATION' else 'pass'); os._exit(77)"
        )
        for stage in ("COUNT","GENERATION"):
            with self.subTest(stage=stage),TemporaryDirectory() as t:
                path=Path(t)/"run.sqlite3"
                child=subprocess.run([sys.executable,"-c",child_code,str(path),stage],
                                     cwd=own.ROOT,capture_output=True,timeout=20)
                self.assertEqual(child.returncode,77,child.stderr)
                l=d.Ledger(path,self.bundle)
                self.assertEqual(l.snapshot()["rows"][0]["state"],stage+"_IN_FLIGHT")
                tr,calls=self.fixture()
                try:
                    result=d.rehearse_next(l,tr)
                    self.assertTrue(result["blocked"])
                    self.assertEqual(calls,[])
                    self.assertEqual(result["held_hypothetical_micro_usd"],126000)
                finally:tr.close()

    def test_concurrent_claim_only_one(self):
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3"
            a=p.ORDER[0];l=d.Ledger(path,self.bundle);r=d.Ledger(path,self.bundle)
            def attempt(x):
                try:x.claim(a,"COUNT");return True
                except TextSubmissionBlocked:return False
            with ThreadPoolExecutor(max_workers=2) as ex:
                self.assertEqual(sorted(ex.map(attempt,(l,r))),[False,True])
            self.assertTrue(l.snapshot()["blocked"])

    def test_known_invalid_answer_accounted_duplicate_id_blocked(self):
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3";tr,calls=self.fixture("invalid_text")
            try:
                r=d.rehearse_next(d.Ledger(path,self.bundle),tr)
                self.assertEqual(r["rows"][0]["state"],"RESPONSE_REJECTED_USAGE_ACCOUNTED")
                self.assertFalse(r["blocked"])
                self.assertEqual(r["rows"][0]["accounted_micro"],10800)
            finally:tr.close()
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3";tr,calls=self.fixture("duplicate")
            try:
                d.rehearse_next(d.Ledger(path,self.bundle),tr)
                r=d.rehearse_next(d.Ledger(path,self.bundle),tr)
                self.assertEqual(r["rows"][1]["state"],"UNKNOWN_GENERATION")
                self.assertTrue(r["blocked"])
                d.rehearse_next(d.Ledger(path,self.bundle),tr)
                self.assertEqual(len(calls),4)
            finally:tr.close()

    def test_nonmock_rejected_and_tampered_request_binding(self):
        import sqlite3
        from contextlib import closing
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3";l=d.Ledger(path,self.bundle)
            with self.assertRaises(TextSubmissionBlocked):d.rehearse_next(l,object())
            with closing(sqlite3.connect(path)) as c:
                c.execute("UPDATE slots SET request_sha='altered' WHERE ordinal=0")
                c.commit()
            with self.assertRaises(TextSubmissionBlocked):d.Ledger(path,self.bundle)

if __name__=="__main__":unittest.main()
