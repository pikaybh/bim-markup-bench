"""Prospective API and private diagnostics controls, no model/GT data."""
import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from tools import probe_external_python_api as api
from src.runner import external_worker_diagnostics as d
from src.runner.ifc_worker import OWN_SOURCE
from src.runner.one_shot_text_transport import digest
from src.runner.docker_isolation import DockerIsolationError
from tools import diagnose_external_bim_edit_11 as frozen

class APIReference(unittest.TestCase):
    def test_pins(self):
        self.assertEqual(digest(api.REPORT.read_bytes()),"1827c1c899c4b978eb939abca39d0221c8122cdd1f631353229cd709e2dc09c7")
        self.assertEqual(digest(api.REFERENCE.read_bytes()),"16b22e79a1056f57b03f07804dd340033b09f8fdb406e0aae5810d6b10556318")
        r=json.loads(api.REPORT.read_bytes())
        self.assertEqual(api.render(r),api.REFERENCE.read_bytes())
        self.assertEqual(r["image_id"],d.worker.IMAGE_ID)
        self.assertEqual(r["probe_sha256"],digest(api.PROBE.encode()))
        self.assertEqual(sum(x["status"]=="PRESENT" for x in r["api"].values()),23)
        self.assertTrue(all(r["generic_api_micro_controls"].values()))
        self.assertEqual(r["api"]["void.add_opening"]["status"],"ABSENT")
        self.assertEqual([x["name"] for x in r["api"]["profile.add_parameterized_profile"]["parameters"]],["file","ifc_class","profile_type"])
        for schema in r["space_attributes"].values():self.assertFalse(schema["ContainedInStructure"]);self.assertTrue(schema["Decomposes"])
        self.assertFalse(r["source_ifc_mounted"]);self.assertFalse(r["ground_truth_mounted"])
        frozen.verify_pins()

class Diagnostics(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory(prefix="external-diagnostic-control-");self.addCleanup(t.cleanup);self.root=Path(t.name)
    def attempt(self,name,script):
        p=self.root/name;sha=digest(OWN_SOURCE.read_bytes())
        r=d.run_reviewed_attempt(source=OWN_SOURCE,source_sha=sha,script=script,reviewed_script_sha=digest(script),attempt_dir=p)
        self.assertEqual(json.loads((p/"attempt.json").read_bytes()),r)
        self.assertEqual(digest((p/"claim.json").read_bytes()),r["claim_sha256"])
        self.assertEqual(digest(OWN_SOURCE.read_bytes()),sha)
        for k in ("stdout","stderr"):
            raw=(p/(k+".bin")).read_bytes()
            self.assertEqual(digest(raw),r["capture"][k+"_sha256"])
            self.assertEqual(len(raw),r["capture"][k+"_bytes"])
        self.assertIn("PRESTART_VERIFIED",r["events"])
        self.assertIn("CLEANUP_CONFIRMED",r["events"])
        print("DIAGNOSTIC_CONTROL",name,r["status"],"returncode",r["capture"]["returncode"],flush=True)
        return p,r
    def test_real_valid_ifc(self):
        p,r=self.attempt("valid",b'import ifcopenshell\nf=ifcopenshell.open("/input/input.ifc")\nf.write("/output/result.ifc")\n')
        self.assertEqual(r["status"],"NATIVE_OUTPUT_RECOVERED")
        self.assertEqual(digest((p/"result.ifc").read_bytes()),r["result_sha256"])
    def test_real_nonzero_exit(self):
        p,r=self.attempt("fail",b'raise TypeError("CONTROL_API_FAILURE")\n')
        self.assertEqual(r["status"],"ISOLATED_NONZERO_EXIT")
        self.assertIn(b"TypeError: CONTROL_API_FAILURE",(p/"stderr.bin").read_bytes())
        self.assertNotEqual(r["capture"]["returncode"],0)
        self.assertFalse((p/"result.ifc").exists())
    def test_real_missing_result(self):
        p,r=self.attempt("missing",b'import ifcopenshell\nf=ifcopenshell.open("/input/input.ifc")\n')
        self.assertEqual(r["status"],"RESULT_EXPORT_REJECTED")
        self.assertEqual(r["capture"]["returncode"],0)
        self.assertFalse((p/"result.ifc").exists())
    def test_real_timeout(self):
        p,r=self.attempt("timeout",b'print("CONTROL_TIMEOUT",flush=True)\nwhile True: pass\n')
        self.assertEqual(r["status"],"WORKER_TIMEOUT")
        self.assertIn(b"CONTROL_TIMEOUT",(p/"stdout.bin").read_bytes())
        self.assertFalse((p/"result.ifc").exists())
    def test_real_capture_cap(self):
        p,r=self.attempt("capture_cap",b'while True: print("X"*8192,flush=True)\n')
        self.assertEqual(r["status"],"WORKER_CAPTURE_FAILED")
        self.assertTrue(r["capture"]["capture_exceeded"])
        self.assertLessEqual((p/"stdout.bin").stat().st_size,d.MAX_STDOUT_BYTES)
        self.assertFalse((p/"result.ifc").exists())
    def test_preflight_and_replay(self):
        code=b'import os\n'
        with self.assertRaises(ValueError):d.run_reviewed_attempt(source=OWN_SOURCE,source_sha=digest(OWN_SOURCE.read_bytes()),script=code,reviewed_script_sha=digest(code),attempt_dir=self.root/"bad")
        self.assertFalse((self.root/"bad").exists())
        p=self.root/"claimed";p.mkdir();code=b'pass\n'
        with self.assertRaises((ValueError,RuntimeError)):d.run_reviewed_attempt(source=OWN_SOURCE,source_sha=digest(OWN_SOURCE.read_bytes()),script=code,reviewed_script_sha=digest(code),attempt_dir=p)
    def test_status_distinction(self):
        events=["PRESTART_VERIFIED","ATTACH_STARTED","CLEANUP_STARTED","CLEANUP_CONFIRMED"]
        trace={"returncode":1,"stdout":b"","stderr":b"", "capture_exceeded":False,"capture_failed":False}
        self.assertEqual(d.classify(events,trace,DockerIsolationError("Worker exceeded external wall clock limit")),"WORKER_TIMEOUT")
        self.assertEqual(d.classify(events,{**trace,"capture_exceeded":True},None),"WORKER_CAPTURE_FAILED")
        self.assertEqual(d.classify(events[:-1],trace,None),"CLEANUP_UNCONFIRMED")
        self.assertEqual(d.classify([],None,None),"WORKER_PRESTART_FAILED")
        self.assertEqual(d.classify(events,{**trace,"stderr":b"OWN trusted fixture IFC outside small return cap"},None),"NONZERO_EXIT_EXPORT_CAP_REPORTED")
if __name__=="__main__":unittest.main()
