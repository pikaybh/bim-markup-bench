"""Live collector admission/SDK wire tests. All HTTP explicitly intercepted."""
from contextlib import closing
from datetime import datetime,timezone,timedelta
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx
from src.runner import own_pilot_live_collection as l
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_pilot_artifact_evaluation as e
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest


class LiveCollectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle=own.prepare()
        cls.reqs,_=d.frozen_requests(cls.bundle)
        cls.answers=own.developer_submissions(cls.bundle)

    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.env=patch.dict(os.environ,{"LOCALAPPDATA":self.temp.name,"OPENAI_MODEL":"","OPENAI_ORG_ID":"","OPENAI_PROJECT_ID":""})
        self.env.start();self.addCleanup(self.env.stop)
        os.environ.pop("OPENAI_MODEL",None)
        self.credential_path=Path(self.temp.name)/".env"
        self.credential_path.write_text("OPENAI_MODEL="+p.MODEL+"\nOPENAI_API_KEY=mock-key-not-a-real-secret\nOPENAI_ORG_ID=org-mockfixture\nOPENAI_PROJECT_ID=proj_mockfixture\n",encoding="utf8")
        cp=patch.object(l,"_credential_path",return_value=self.credential_path)
        cp.start();self.addCleanup(cp.stop)
        self.root=l.local_root();self.root.mkdir()
        now=datetime.now(timezone.utc)
        fmt=lambda t:t.strftime("%Y-%m-%dT%H:%M:%SZ")
        self.data={"protocol_id":p.PROTOCOL_ID,"manifest_sha256":d.MANIFEST_SHA,
                   "source_sha256":self.bundle.source_sha,"model":p.MODEL,
                   "max_token_cost_usd":str(p.PROPOSED_CAP),"input_usd_per_million":str(p.INPUT_RATE),
                   "output_usd_per_million":str(p.OUTPUT_RATE),
                   "approved_scope":"OWN_SYNTHETIC_THREE_ARM_COLLECTION_ONLY",
                   "operator":"OFFLINE_TEST_FIXTURE_ONLY",
                   "approved_at_utc":fmt(now-timedelta(minutes=1)),
                   "expires_at_utc":fmt(now+timedelta(hours=1)),
                   "organization":"org-mockfixture","project":"proj_mockfixture",
                   "authorize_own_source_transfer":True,"authorize_collection":True,
                   "count_endpoint_cost_reviewed":True,"non_token_costs_reviewed":True,
                   "authorize_candidate_execution":False}

    def approve(self,**changes):
        raw=d.render(self.data|changes).encode()
        (self.root/"approval.json").write_bytes(raw)
        return digest(raw)

    def mock(self,mode="ok"):
        calls=[]
        def handler(req):
            body=json.loads(req.content);path=req.url.path
            matches=[a for a in p.ORDER if body==(p.count_request(self.reqs[a]) if path==d.COUNT_PATH else self.reqs[a])]
            self.assertEqual(len(matches),1)
            a=matches[0]
            self.assertEqual(req.headers.get("OpenAI-Organization"),self.data["organization"])
            self.assertEqual(req.headers.get("OpenAI-Project"),self.data["project"])
            calls.append((a,path))
            if path==d.COUNT_PATH:
                if mode=="bad_count":return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":20001})
                return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":12000})
            if mode=="timeout":raise httpx.ReadTimeout("offline fixture")
            body={"id":"resp_fixture_"+a,"object":"response","created_at":1796027550,
                  "model":p.MODEL,"status":"completed","service_tier":"default",
                  "output":[{"type":"message","role":"assistant","status":"completed",
                     "content":[{"type":"output_text","text":self.answers[a].decode()}]}],
                  "usage":{"input_tokens":12000,"output_tokens":400,"total_tokens":12400,
                    "input_tokens_details":{"cached_tokens":0},
                    "output_tokens_details":{"reasoning_tokens":100}}}
            if mode=="cache_write":body["usage"]["input_tokens_details"]["cache_write_tokens"]=1
            return httpx.Response(200,json=body)
        def client(**kwargs):return httpx.Client(transport=httpx.MockTransport(handler),**kwargs)
        return patch.object(l.LiveTransport,"_make_http_client",side_effect=client),calls

    def test_preflight_no_network_and_missing_consent(self):
        with patch.object(l.LiveTransport,"_make_http_client") as create:
            report=l.preflight()
            self.assertFalse(report["approval_file_present"])
            self.assertFalse(report["model_launch_allowed"])
            self.assertEqual(report["provider_calls"],0)
            with self.assertRaises(TextSubmissionBlocked):l.LiveLedger(self.root,self.bundle,"0"*64)
            self.assertFalse((self.root/"collection.sqlite3").exists())
            create.assert_not_called()

    def test_existing_dotenv_default_project_and_model_mismatch(self):
        self.credential_path.write_text("OPENAI_MODEL="+p.MODEL+"\nOPENAI_API_KEY=mock-key-not-a-real-secret\n",encoding="utf8")
        self.data.update(organization=None,project=None)
        sha=self.approve()
        self.assertTrue(l.preflight()["existing_dotenv_model_and_key_valid"])
        ledger=l.LiveLedger(self.root,self.bundle,sha)
        mock,calls=self.mock()
        with mock:
            tr=l.LiveTransport(ledger)
            try:
                self.assertEqual(l.collect_next(ledger,tr)["rows"][0]["state"],d.TERMINAL[0])
                self.assertEqual(len(calls),2)
            finally:tr.close()
        self.credential_path.write_text("OPENAI_MODEL=gpt-5.4-mini-2026-03-17\nOPENAI_API_KEY=mock-key-not-a-real-secret\n",encoding="utf8")
        self.assertFalse(l.preflight()["existing_dotenv_model_and_key_valid"])
        with self.assertRaises(TextSubmissionBlocked):l.LiveTransport(ledger)

    def test_scope_timestamp_and_digest_rejected(self):
        for changes in ({"model":"alias"},{"max_token_cost_usd":"1.0"},
                        {"source_sha256":"0"*64},{"authorize_own_source_transfer":False},
                        {"authorize_candidate_execution":True},{"count_endpoint_cost_reviewed":False},
                        {"non_token_costs_reviewed":False},{"expires_at_utc":"2000-01-01T00:00:00Z"},
                        {"organization":"other"},{"project":""}):
            with self.subTest(changes=changes),self.assertRaises(TextSubmissionBlocked):
                l.LiveLedger(self.root,self.bundle,self.approve(**changes))
        self.approve()
        with self.assertRaises(TextSubmissionBlocked):l.LiveLedger(self.root,self.bundle,"0"*64)
        self.assertFalse((self.root/"collection.sqlite3").exists())

    def test_three_ordered_slots_actual_sdk_and_wire_guard(self):
        sha=self.approve()
        mock,calls=self.mock()
        with mock:
            for a in p.ORDER:
                ledger=l.LiveLedger(self.root,self.bundle,sha)
                tr=l.LiveTransport(ledger)
                try:
                    result=l.collect_next(ledger,tr)
                    self.assertEqual(next(r for r in result["rows"] if r["arm"]==a)["state"],d.TERMINAL[0])
                finally:tr.close()
            ledger=l.LiveLedger(self.root,self.bundle,sha)
            self.assertEqual(calls,[(a,path) for a in p.ORDER for path in (d.COUNT_PATH,d.GEN_PATH)])
            result=ledger.snapshot()
            self.assertEqual(len(result["count_artifacts"]),3)
            self.assertEqual(len(result["response_artifacts"]),3)
            self.assertEqual(result["reported_standard_token_estimate_micro_usd"],4200)
            self.assertFalse(result["provider_invoice_reconciled"])
            self.assertFalse(result["candidate_execution_authorized"])
            # mock-only evaluation entry point must reject actual collection ledger.
            with self.assertRaises(TextSubmissionBlocked):e.evaluate_once(ledger,p.ORDER[0])
            with self.assertRaises(TextSubmissionBlocked):d.Ledger(ledger.path,self.bundle)

    def test_no_credential_or_changed_consent_stops_before_send(self):
        sha=self.approve();ledger=l.LiveLedger(self.root,self.bundle,sha)
        mock,calls=self.mock()
        with mock:
            with patch.object(l,"_credential_path",return_value=Path(self.temp.name)/"missing.env"):
                with self.assertRaises(TextSubmissionBlocked):l.LiveTransport(ledger)
            tr=l.LiveTransport(ledger)
            try:
                self.approve(operator="changed")
                with self.assertRaises(TextSubmissionBlocked):l.collect_next(ledger,tr)
                self.assertEqual(calls,[])
            finally:tr.close()

    def test_uncertain_count_generation_and_unpriced_cache_write_hold(self):
        for mode,expected,n in (("bad_count","UNKNOWN_COUNT",1),
                                ("timeout","UNKNOWN_GENERATION",2),
                                ("cache_write","UNKNOWN_GENERATION",2)):
            with self.subTest(mode=mode):
                # Independent temporary test root only; production fixed path
                # cannot be selected by a command-line flag.
                with TemporaryDirectory() as t,patch.dict(os.environ,{"LOCALAPPDATA":t}):
                    self.root=l.local_root();self.root.mkdir();sha=self.approve()
                    mock,calls=self.mock(mode)
                    with mock:
                        ledger=l.LiveLedger(self.root,self.bundle,sha);tr=l.LiveTransport(ledger)
                        try:
                            r=l.collect_next(ledger,tr)
                            self.assertEqual(r["rows"][0]["state"],expected)
                            self.assertTrue(r["blocked"])
                            self.assertGreaterEqual(r["reserved_estimated_micro_usd"],15000)
                            l.collect_next(ledger,tr)
                            self.assertEqual(len(calls),n)
                        finally:tr.close()

    def test_priced_cache_reconciliation_preserves_first_request_and_budget(self):
        sha=self.approve()
        # First received response is deliberately rejected by the original
        # accounting gate, just as happened with the real provider.
        calls=[]
        def handler(req):
            body=json.loads(req.content)
            path=req.url.path
            a=next(a for a in p.ORDER if body==(p.count_request(self.reqs[a]) if path==d.COUNT_PATH else self.reqs[a]))
            calls.append((a,path))
            if path==d.COUNT_PATH:return httpx.Response(200,json={"object":"response.input_tokens","input_tokens":12000})
            return httpx.Response(200,json={"object":"response","model":p.MODEL,"id":"resp_cache_"+a,
                "status":"completed","service_tier":"default","output":[{"type":"message","role":"assistant","status":"completed",
                "content":[{"type":"output_text","text":self.answers[a].decode()}]}],
                "usage":{"input_tokens":12000,"output_tokens":400,"total_tokens":12400,
                "input_tokens_details":{"cached_tokens":0,"cache_write_tokens":11997,
                "cache_write_tokens_details":{"ttl_30m_tokens":11997,"ttl_12h_tokens":0}},
                "output_tokens_details":{"reasoning_tokens":100}}})
        with patch.object(l.LiveTransport,"_make_http_client",side_effect=lambda **kwargs:httpx.Client(transport=httpx.MockTransport(handler),**kwargs)):
            ledger=l.LiveLedger(self.root,self.bundle,sha);tr=l.LiveTransport(ledger)
            try:
                first=l.collect_next(ledger,tr)
                self.assertTrue(first["blocked"])
                self.assertEqual(first["rows"][0]["state"],"UNKNOWN_GENERATION")
                body_sha=first["response_artifacts"][0]["body_sha"]
                with self.assertRaises(TextSubmissionBlocked):ledger.reconcile_first_cache_receipt("0"*64)
                recovered=ledger.reconcile_first_cache_receipt(body_sha)
                self.assertFalse(recovered["blocked"])
                self.assertEqual(recovered["cache_accounting_reconciliation"]["original_slot_states"][0],"UNKNOWN_GENERATION")
                self.assertEqual(recovered["rows"][0]["accounted_micro"],2900)
                self.assertEqual(recovered["reserved_estimated_micro_usd"],15000)
                with self.assertRaises(TextSubmissionBlocked):ledger.reconcile_first_cache_receipt(body_sha)
                for _ in range(2):result=l.collect_next(ledger,tr)
                self.assertTrue(all(x["state"] in d.TERMINAL for x in result["rows"]))
                self.assertEqual(len(calls),6)
                self.assertEqual(result["accounted_with_count_contingency_micro_usd"],8700)
                self.assertEqual(result["reserved_estimated_micro_usd"],0)
            finally:tr.close()
        reopened=l.LiveLedger(self.root,self.bundle,sha)
        self.assertEqual(reopened.snapshot()["cache_accounting_reconciliation"]["source_response_body_sha256"],body_sha)

    def test_committed_count_claim_no_second_wire_request(self):
        sha=self.approve();ledger=l.LiveLedger(self.root,self.bundle,sha)
        ledger.claim(p.ORDER[0],"COUNT")
        mock,calls=self.mock()
        with mock:
            reopened=l.LiveLedger(self.root,self.bundle,sha);tr=l.LiveTransport(reopened)
            try:
                self.assertTrue(l.collect_next(reopened,tr)["blocked"])
                self.assertEqual(calls,[])
            finally:tr.close()

    def test_same_claim_cannot_send_twice_even_with_new_transport(self):
        sha=self.approve();ledger=l.LiveLedger(self.root,self.bundle,sha)
        mock,calls=self.mock()
        with mock:
            a=p.ORDER[0];ledger.claim(a,"COUNT")
            first=l.LiveTransport(ledger)
            try:raw=first.send(a,"COUNT")
            finally:first.close()
            second=l.LiveTransport(ledger)
            try:
                with self.assertRaises(TextSubmissionBlocked):second.send(a,"COUNT")
                self.assertEqual(calls,[(a,d.COUNT_PATH)])
            finally:second.close()
            self.assertTrue(ledger.settle_count(a,raw))

    def test_wire_guard_rejects_changed_body_before_mock_http(self):
        sha=self.approve();ledger=l.LiveLedger(self.root,self.bundle,sha)
        mock,calls=self.mock()
        with mock:
            tr=l.LiveTransport(ledger)
            try:
                ledger.claim(p.ORDER[0],"COUNT")
                req=p.count_request(self.reqs[p.ORDER[0]])
                # Direct attempt lacks expected one-use stage binding.
                with self.assertRaises(Exception):
                    tr.client.responses.input_tokens.count(**req)
                self.assertEqual(calls,[])
            finally:tr.close()


if __name__=="__main__":unittest.main()
