"""Common runner tests: native Docker dispatch is mocked ONLY in unit tests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.runner import own_common_runner as r
from src.runner.own_common_evaluator import evaluate
from src.runner.worker_admission import verify_local_own_worker
from src.runner.one_shot_text_transport import digest,TextSubmissionBlocked

# Unit-only counters. The actual CLI independently measures reference BPE.
COUNTS={e:{"input":1000,"output":100} for e in ("cl100k_base","o200k_base")}


class OwnCommonRunnerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b=r.prepare()
        cls.raw=r.developer_submissions(cls.b)

    def test_complete_common_packet_and_independent_targets(self):
        packets=[json.loads(r.packet(self.b,a)) for a in r.ARMS]
        self.assertEqual(packets[0]["shared"],packets[1]["shared"])
        self.assertEqual(packets[1]["shared"],packets[2]["shared"])
        self.assertEqual(set(packets[0]["shared"]["source_text"]),set(r.ALL_NAMES))
        for a,p in zip(r.ARMS,packets):
            self.assertEqual(p["treatment"]["base_sha256"],digest(self.b.base(a)))
            self.assertNotIn("expected_wall_height.ifc",r.packet(self.b,a))
            self.assertNotIn("ground_truth.ifc",r.packet(self.b,a))
        self.assertNotIn(r.NATIVE_CONTROL.decode(),r.packet(self.b,"I_NATIVE"))

    def test_actual_declarative_artifacts_common_evaluator(self):
        with TemporaryDirectory() as t:
            folder=Path(t)
            for arm in ("D_FULL","D_MANAGED"):
                row=r._run_arm(self.b,arm,self.raw[arm],COUNTS,folder)
                self.assertEqual(row["status"],"PASS",row)
                self.assertTrue(row["text_submission_accepted"])
                self.assertTrue(row["candidate_executed"])
                self.assertTrue(row["native_artifact_published"])
                path=folder/(arm+".ifc")
                self.assertEqual(digest(path.read_bytes()),row["result_sha256"])
                grade=evaluate(r.OWN_SOURCE,path)
                self.assertEqual(grade,row["common_evaluation"])
                self.assertEqual(grade["entity_count"],138)
            self.assertEqual(digest(r.OWN_SOURCE.read_bytes()),r.EXPECTED_OWN_SOURCE_SHA256)

    def test_valid_but_wrong_edit_rejected_and_no_publication(self):
        with TemporaryDirectory() as t:
            folder=Path(t)
            for arm in ("D_FULL","D_MANAGED"):
                wrong=self.raw[arm].replace(b'3.3',b'3.2')
                row=r._run_arm(self.b,arm,wrong,COUNTS,folder)
                self.assertEqual(row["status"],"EVALUATION_REJECTED",row)
                self.assertTrue(row["candidate_executed"])
                self.assertFalse(row["native_artifact_published"])
                self.assertFalse((folder/(arm+".ifc")).exists())
            self.assertEqual(list(folder.iterdir()),[])
            with self.assertRaises(ValueError):
                evaluate(r.OWN_SOURCE,r.OWN_SOURCE)

    def test_bad_submission_and_reference_budget_rejected(self):
        with TemporaryDirectory() as t:
            folder=Path(t)
            for arm in r.ARMS:
                row=r._run_arm(self.b,arm,b"{}",COUNTS,folder)
                self.assertEqual(row["status"],"SUBMISSION_REJECTED")
                self.assertFalse(row["candidate_executed"])
                self.assertFalse(row["text_submission_accepted"])
                for cap in ({"input":20001,"output":1},{"input":1,"output":6001}):
                    row=r._run_arm(self.b,arm,self.raw[arm],{"cl100k_base":cap},folder)
                    self.assertEqual(row["status"],"REFERENCE_BUDGET_REJECTED")
            self.assertEqual(list(folder.iterdir()),[])

    def test_native_engine_unavailable_or_noncontrol_no_execution(self):
        from subprocess import CompletedProcess
        unavailable=verify_local_own_worker(r.IMAGE_ID,
            invoke=lambda _:CompletedProcess([],1,"","unavailable"))
        with TemporaryDirectory() as t, \
                patch.object(r,"verify_local_own_worker",return_value=unavailable) as host, \
                patch.object(r,"run_offline_own_generated_candidate") as worker:
            folder=Path(t)
            row=r._run_arm(self.b,"I_NATIVE",self.raw["I_NATIVE"],COUNTS,folder)
            self.assertEqual(row["status"],"BLOCKED_LOCAL_DOCKER_ENGINE_UNAVAILABLE")
            self.assertTrue(row["python_syntax_preflight_pass"])
            self.assertTrue(row["text_submission_accepted"])
            self.assertFalse(row["candidate_executed"])
            self.assertIsNone(row["common_evaluation"])
            raw=self.raw["I_NATIVE"].replace(b"3.3",b"3.2")
            row=r._run_arm(self.b,"I_NATIVE",raw,COUNTS,folder)
            self.assertEqual(row["status"],"BLOCKED_NONCONTROL_PYTHON")
            self.assertEqual(host.call_count,1)
            worker.assert_not_called()
            self.assertEqual(list(folder.iterdir()),[])

    def test_exclusive_publication_does_not_overwrite(self):
        with TemporaryDirectory() as t:
            folder=Path(t);dest=folder/"D_FULL.ifc";dest.write_bytes(b"existing")
            row=r._run_arm(self.b,"D_FULL",self.raw["D_FULL"],COUNTS,folder)
            self.assertNotEqual(row["status"],"PASS")
            self.assertEqual(dest.read_bytes(),b"existing")

    def test_evaluator_rejects_other_attribute_on_changed_solid(self):
        # Trusted native fixture mutation ONLY, no submitted code execution.
        import ifcopenshell
        with TemporaryDirectory() as t:
            f=ifcopenshell.open(str(r.OWN_SOURCE))
            wall=f.by_type("IfcWall")[0]
            solid=next(x for rep in wall.Representation.Representations for x in rep.Items
                       if x.is_a("IfcExtrudedAreaSolid"))
            solid.Depth=3.3
            solid.ExtrudedDirection=solid.Position.RefDirection
            bad=Path(t)/"bad.ifc";f.write(str(bad))
            with self.assertRaises(ValueError):evaluate(r.OWN_SOURCE,bad)


if __name__=="__main__":unittest.main()
