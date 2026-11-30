"""Offline admission negatives; no external provider or candidate execution."""
import unittest
from unittest.mock import patch
from src.runner import own_crud_isolated_worker as w
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest

class CrudWorkerAdmissionTests(unittest.TestCase):
    def test_exact_controls_bound(self):
        for task,code in w.CONTROLS.items():
            with self.subTest(task=task):
                case,entry=w.bind(task,code,w.CONTROL_SHA[task])
                self.assertEqual(case["id"],task)
                self.assertEqual(entry["task_id"],task)
    def test_unknown_task_rejected_before_docker(self):
        code=next(iter(w.CONTROLS.values()))
        with patch.object(w,"verify_local_own_worker") as docker:
            with self.assertRaises(TextSubmissionBlocked):
                w.run_control("EXTERNAL-001",code,digest(code))
            docker.assert_not_called()
    def test_wrong_script_or_task_binding_rejected_before_docker(self):
        task,code=next(iter(w.CONTROLS.items()))
        other=next(k for k in w.CONTROLS if k!=task)
        for a,b,h in ((task,code,"0"*64),(task,code+b"\n",digest(code+b"\n")),
                      (other,code,digest(code))):
            with self.subTest(task=a,sha=h),patch.object(w,"verify_local_own_worker") as docker:
                with self.assertRaises(TextSubmissionBlocked):w.run_control(a,b,h)
                docker.assert_not_called()
    def test_manifest_or_evaluator_drift_rejected(self):
        task,code=next(iter(w.CONTROLS.items()))
        for field in ("PIN","CORE_SHA"):
            with self.subTest(field=field),patch.object(w,field,"0"*64),patch.object(w,"verify_local_own_worker") as docker:
                with self.assertRaises(TextSubmissionBlocked):
                    w.run_control(task,code,digest(code))
                docker.assert_not_called()
if __name__=="__main__":unittest.main()
