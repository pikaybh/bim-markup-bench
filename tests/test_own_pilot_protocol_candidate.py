"""Offline fake-receipt controls; no SDK, API, or candidate execution."""
from copy import deepcopy
from decimal import Decimal
import json
import unittest

from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import TextSubmissionBlocked

class PilotCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle=own.prepare()
        cls.submissions=own.developer_submissions(cls.bundle)

    def response(self,arm,*,i=12000,o=400,status="completed"):
        return {"id":"resp_fake_"+arm,"model":p.MODEL,"status":status,
                "usage":{"input_tokens":i,"output_tokens":o,"total_tokens":i+o,
                         "input_tokens_details":{"cached_tokens":0},
                         "output_tokens_details":{"reasoning_tokens":100}},
                "output":[{"type":"reasoning","summary":[]},
                    {"type":"message","role":"assistant","status":"completed",
                     "content":[{"type":"output_text","text":self.submissions[arm].decode()}]}]}

    def test_requests_snapshot_and_matched_shared_context(self):
        requests=[p.request(self.bundle,a) for a in p.ORDER]
        for r in requests:
            self.assertEqual(r["model"],p.MODEL)
            self.assertEqual(r["reasoning"],{"effort":"low"})
            self.assertEqual(r["max_output_tokens"],6000)
            self.assertEqual(r["tools"],[])
            self.assertFalse(r["store"])
            self.assertEqual(r["truncation"],"disabled")
            self.assertEqual(r["service_tier"],"default")
            self.assertEqual(p.count_request(r)["input"],r["input"])
        self.assertTrue(all(json.loads(r["input"])["shared"]==
                            json.loads(requests[0]["input"])["shared"] for r in requests))
        self.assertEqual(p.estimated_cost(20000,6000)*3,Decimal("0.126"))
        self.assertNotIn(own.NATIVE_CONTROL.decode(),requests[1]["input"])

    def test_all_three_replay_valid_no_execution(self):
        s=p.ReceiptReplay(self.bundle)
        for a in p.ORDER:
            s.admit(a,12000)
            r=s.receive(a,self.response(a))
            self.assertEqual(r["status"],"TEXT_VALIDATED_NATIVE_EXECUTION_NOT_AUTHORIZED")
            self.assertEqual(r["usage"]["reasoning_tokens"],100)
        report=s.report()
        self.assertFalse(report["halted"])
        self.assertEqual(Decimal(report["simulated_reserved_usd"]),Decimal(0))
        self.assertEqual(Decimal(report["simulated_accounted_standard_cost_usd"]),
                         p.estimated_cost(12000,400)*3)
        self.assertIsNone(report["actual_provider_charge_usd"])
        self.assertFalse(report["native_execution_authorized"])
        with self.assertRaises(TextSubmissionBlocked):s.admit(p.ORDER[0],12000)

    def test_unknown_usage_holds_reservation_and_stops(self):
        a=p.ORDER[0]
        for variant in ("timeout","missing_usage","wrong_model","over_cap","count_mismatch","invalid_total"):
            with self.subTest(variant=variant):
                s=p.ReceiptReplay(self.bundle);s.admit(a,12000)
                r=self.response(a)
                if variant=="timeout":s.unknown(a)
                else:
                    if variant=="missing_usage":del r["usage"]
                    if variant=="wrong_model":r["model"]="alias"
                    if variant=="over_cap":r["usage"].update(output_tokens=6001,total_tokens=18001)
                    if variant=="count_mismatch":r["usage"].update(input_tokens=12001,total_tokens=12401)
                    if variant=="invalid_total":r["usage"]["total_tokens"]=7
                    s.receive(a,r)
                report=s.report()
                self.assertTrue(report["halted"])
                self.assertEqual(report["rows"][a]["status"],"UNKNOWN_USAGE_HOLD_FULL_RESERVE")
                self.assertGreaterEqual(Decimal(report["simulated_reserved_usd"]),Decimal(".126"))
                with self.assertRaises(TextSubmissionBlocked):s.admit(p.ORDER[1],12000)

    def test_incomplete_or_invalid_response_still_counts_usage(self):
        a=p.ORDER[0]
        for variant in ("incomplete","refusal","malformed","tool","extra_message","over_bytes"):
            with self.subTest(variant=variant):
                s=p.ReceiptReplay(self.bundle);s.admit(a,12000)
                r=self.response(a)
                if variant=="incomplete":r["status"]="incomplete";r["output"]=[]
                if variant=="refusal":r["output"][1]["content"]=[{"type":"refusal","refusal":"no"}]
                if variant=="malformed":r["output"][1]["content"][0]["text"]="{}"
                if variant=="tool":r["output"].append({"type":"function_call"})
                if variant=="extra_message":r["output"].append(deepcopy(r["output"][1]))
                if variant=="over_bytes":r["output"][1]["content"][0]["text"]="x"*32769
                row=s.receive(a,r)
                self.assertIn(row["status"],("INCOMPLETE_USAGE_ACCOUNTED","RESPONSE_REJECTED_USAGE_ACCOUNTED"))
                self.assertEqual(Decimal(row["estimated_standard_cost_usd"]),p.estimated_cost(12000,400))
                self.assertFalse(s.report()["halted"])
                s.admit(p.ORDER[1],12000)

    def test_order_count_duplicate_id_and_inflight(self):
        s=p.ReceiptReplay(self.bundle)
        with self.assertRaises(TextSubmissionBlocked):s.admit(p.ORDER[1],12000)
        for n in (None,True,0,20001):
            with self.assertRaises(TextSubmissionBlocked):s.admit(p.ORDER[0],n)
        s.admit(p.ORDER[0],12000)
        with self.assertRaises(TextSubmissionBlocked):s.admit(p.ORDER[1],12000)
        first=self.response(p.ORDER[0]);s.receive(p.ORDER[0],first)
        s.admit(p.ORDER[1],12000);second=self.response(p.ORDER[1]);second["id"]=first["id"]
        s.receive(p.ORDER[1],second)
        self.assertTrue(s.report()["halted"])

if __name__=="__main__":unittest.main()
