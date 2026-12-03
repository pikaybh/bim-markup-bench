"""Offline checks against immutable redacted reports; no DB/API/Docker."""
import copy,unittest
from tools import analyze_creation_guidance_actual as a
from src.runner.one_shot_text_transport import TextSubmissionBlocked

class ActualAnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c,cls.e=a.load()
    def test_frozen_results_and_denominator(self):
        r=a.analyze(self.c,self.e)
        self.assertEqual((r["total"]["slots"],r["total"]["passed"],r["total"]["failed"],r["total"]["unresolved"]),(36,20,16,0))
        self.assertEqual([r["by_arm"][x]["passed"] for x in a.ARMS],[1,9,10])
        self.assertEqual(sum(x["n"] for x in r["submission_rejections"]),16)
        self.assertEqual(r["total"]["input_tokens"],248674)
        self.assertEqual(r["total"]["output_tokens"],31710)
    def test_pair_counts_and_token_differences(self):
        r=a.analyze(self.c,self.e)
        g=r["guidance_comparison"]
        self.assertEqual([g[x]["net_success_difference_right_minus_left"] for x in a.ARMS],[1,1,-2])
        self.assertEqual(g["D_MANAGED"]["categories"],{"both_pass":3,"left_only":1,"right_only":2,"neither_pass":0,"unresolved":0})
        self.assertEqual(g["D_MANAGED"]["all_attempt_token_difference"]["output_tokens"],-1335)
        self.assertEqual(g["D_FULL"]["paired_success_only"]["n"],0)
        self.assertIsNone(g["D_FULL"]["paired_success_only"]["token_difference"])
    def test_tampered_evaluation_binding(self):
        e=copy.deepcopy(self.e);slot=next(iter(e["results"]))
        e["results"][slot]["claim"]["response_sha256"]="0"*64
        with self.assertRaises(TextSubmissionBlocked):a.analyze(self.c,e)
    def test_missing_slot_not_silently_excluded(self):
        e=copy.deepcopy(self.e);e["results"].pop(next(iter(e["results"])))
        with self.assertRaises(TextSubmissionBlocked):a.analyze(self.c,e)
if __name__=="__main__":unittest.main()
