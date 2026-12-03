"""Immutable first3 result and continuation contract."""
import json,unittest
from tools import evaluate_external_bim_edit_first3 as e
class First3(unittest.TestCase):
    def test_frozen_reports(self):
        pins={e.COLLECTION:"00aedd8239e36037cce1f4966983fdf1d65dffc885229e5541a5eac43748706f",
              e.EVALUATION:"0f2cf8addf07aad1fbaa67dab9bb5a1f2930b0b13054b79dd3603ebcd23137c4",
              e.CONTINUATION:"9989f2950c36ad83181b1959439f98a966ddec64e3d69b199aa6793148aa5f62"}
        for p,h in pins.items():self.assertEqual(e.digest(p.read_bytes()),h)
        c=json.loads(e.COLLECTION.read_bytes());r=json.loads(e.EVALUATION.read_bytes());n=json.loads(e.CONTINUATION.read_bytes())
        self.assertEqual((r["passed"],r["failed"],r["unresolved"]),(2,7,0))
        self.assertEqual(c["cost"]["rounded_accounted_micro_usd"],374597)
        self.assertEqual(r["collection_sha256"],pins[e.COLLECTION])
        self.assertEqual(n["collection_sha256"],pins[e.COLLECTION])
        done={x["slot"]:x for x in n["completed_slots"]};remaining={x["slot"]:x for x in n["remaining_slots"]}
        self.assertEqual(len(done),9);self.assertEqual(len(remaining),24)
        self.assertFalse(set(done)&set(remaining))
        self.assertEqual(set(done),set(c["slots"]))
        self.assertEqual(set(done),set(r["results"]))
        for s,x in done.items():
            self.assertEqual(x["request_sha256"],c["slots"][s]["request_sha256"])
            self.assertEqual(x["response_body_sha256"],c["slots"][s]["response_body_sha256"])
        screen=json.loads(e.w.c.screen.REPORT.read_bytes())
        original={t["task_id"]+"/"+a:row["request_sha256"] for t in screen["rows"] if t["status"]=="LOCAL_REQUEST_READY_RIGHTS_AND_APPROVAL_PENDING" for a,row in t["arms"].items()}
        self.assertEqual({s:x["request_sha256"] for s,x in (done|remaining).items()},original)
        self.assertEqual(sum(x["result"]["generated_python_executed"] for x in r["results"].values()),2)
        self.assertFalse(r["official_equivalence"])
if __name__=="__main__":unittest.main()
