"""Read-only pinned acquisition and source screen tests; no network or model."""
import json,unittest
from collections import Counter
from tools import select_external_unseen_candidate as s
from tools import acquire_external_unseen_candidate as a
from tools import screen_external_unseen_candidate as f
class UnseenEvidence(unittest.TestCase):
    def test_git_blob_identity(self):
        raw=b"hello\n"
        meta={"size":6,"oid":"ce013625030ba8dba906f756967f9e9ca394464a"}
        self.assertEqual(a.verified(raw,meta),s.sha(raw))
        with self.assertRaises(ValueError):a.verified(b"Hello\n",meta)
        with self.assertRaises(ValueError):a.verified(raw,{**meta,"lfs":True})
    def test_acquired_pins_and_balanced_order(self):
        q,files,rows=a.metadata()
        self.assertEqual(len(rows),9)
        acq=json.loads(s.load_pin(a.REPORT,f.ACQ_SHA))
        self.assertEqual(acq["total_bytes"],2073566)
        for t,src,ref,order in rows:
            r=next(r for r in acq["rows"] if r["task_id"]==t["task_id"])
            self.assertEqual(r["arm_order"],order)
            for k,p,sub in (("source",src,"sources"),("reference",ref,"sealed-references")):
                # Verify bytes only; never parse new reference geometry.
                raw=(a.root()/sub/(t["task_id"]+".ifc")).read_bytes()
                self.assertEqual(a.verified(raw,files[p]),r[k]["sha256"])
        for op in s.OPS:
            for pos in range(3):self.assertEqual(Counter(r["arm_order"][pos] for r in acq["rows"] if r["operation"]==op),Counter(s.ARMS))
        self.assertFalse(acq["reference_semantics_read"])
        self.assertFalse(acq["provider_transfer_approved"])
    def test_source_screen_blockers(self):
        q=json.loads(s.load_pin(f.REPORT,"4aee14078fac3b1a528f7b489f7f0e34a587ad7c345c7245f9c2c2c11613f36e"))
        ex=q["exposure"];rs=ex["rows"]
        self.assertEqual(len(rs),9)
        self.assertEqual(ex["prior_ifc_paths_skipped"],0)
        self.assertEqual(sum(r["max_prior_shared_element_guids"]>0 for r in rs.values()),7)
        self.assertTrue(all(r["max_prior_shared_spatial_guids"]>0 for r in rs.values()))
        self.assertFalse(any(r["source_exact_duplicate_in_prior_cache"] or r["reference_exact_duplicate_in_prior_cache"] for r in rs.values()))
        self.assertEqual(q["ready_tasks"],8)
        self.assertEqual(q["ready_slots"],24)
        self.assertEqual(q["max_reference_tokens"],275489)
        self.assertFalse(q["launch_allowed"])
        self.assertFalse(q["independent_lineage_verified"])
        self.assertEqual(q["provider_calls"],0)
        for r in q["rows"]:
            self.assertEqual(len(r["arms"]),3)
            self.assertEqual({x["shared_sha256"] for x in r["arms"].values()},{r["shared_sha256"]})
if __name__=="__main__":unittest.main()
