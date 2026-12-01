"""Admission and grading orchestration regressions; no real provider calls."""
import unittest
from unittest.mock import patch
from tools import creation_guidance_isolated_controls as w
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest


class IsolatedControlsTests(unittest.TestCase):
    def test_all_six_pinned_scripts(self):
        self.assertEqual(len(w.SCRIPT_SHA),6)
        for case in w.a.cases():
            task=case["id"];script=w.control_script(case)
            c,e=w.bind(task,script,w.SCRIPT_SHA[task])
            self.assertEqual(c,case)
            self.assertEqual(e["task_id"],task)
            self.assertEqual(digest(script),w.SCRIPT_SHA[task])

    def test_untrusted_admission_blocked_before_worker(self):
        case,other=w.a.cases()[:2]
        task=case["id"];script=w.control_script(case)
        for t,s,h in ((task,script,"0"*64),(task,script+b"\n",digest(script+b"\n")),
                      (other["id"],script,digest(script)),("EXTERNAL",script,digest(script))):
            with self.subTest(task=t,sha=h),patch.object(w,"check_worker") as worker:
                with self.assertRaises(TextSubmissionBlocked):w.run_control(t,s,h)
                worker.assert_not_called()

    def test_frozen_core_or_manifest_drift(self):
        c=w.a.cases()[0];script=w.control_script(c)
        for field in ("PIN","CORE_SHA"):
            with patch.object(w,field,"0"*64),patch.object(w,"check_worker") as worker:
                with self.assertRaises(TextSubmissionBlocked):w.run_control(c["id"],script,digest(script))
                worker.assert_not_called()


if __name__=="__main__":unittest.main()
