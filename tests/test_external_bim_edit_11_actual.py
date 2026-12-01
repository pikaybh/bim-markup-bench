"""Frozen 11-task result and disjoint resume regression."""
import unittest,json
from tools import analyze_external_bim_edit_11_actual as a
class Actual11(unittest.TestCase):
    def test_aggregate(self):
        pins={a.e.COLLECTION:"757f321519515481346ccbdf2efe95b267605e184e0c2981e8835b777f126bab",
              a.e.EVALUATION:"9e7440393e2b1e70a0bef1907479c1ad95255142efba30a77022fdac301eb31b",
              a.e.GT_IDENTITY:"2fb189a6f3b37ebb103416a50605d9810ae573c77e1b09423d3d0f6a7ed9dc58",
              a.REPORT:"e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9"}
        for path,pin in pins.items():self.assertEqual(a.digest(path.read_bytes()),pin)
        r=a.analyze()
        self.assertEqual(a.REPORT.read_bytes(),(json.dumps(r,sort_keys=True,indent=2)+"\n").encode())
        self.assertEqual((r["total"]["strict_pass"],r["total"]["strict_fail"],r["total"]["strict_unresolved"]),(3,26,4))
        self.assertEqual(r["reused_completed_slots"],9)
        self.assertEqual(r["new_generation_calls"],24)
        self.assertEqual(r["cost"]["accounted_micro_usd"],1363088)
        self.assertFalse(r["official_equivalence"])
        self.assertEqual([r["by_arm"][x]["output_tokens"] for x in a.ARMS],[6662,10988,14650])
if __name__=="__main__":unittest.main()
