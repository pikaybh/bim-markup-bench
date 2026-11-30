"""Offline mock response -> durable artifact -> actual OWN grading."""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src.runner import own_pilot_artifact_evaluation as e
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest
from tests import test_own_pilot_durable_transport as fixtures


class ArtifactEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b=own.prepare()

    def transport(self,*,alternate=False,wrong_xml=False,noncontrol=False,mode="ok"):
        f=fixtures.DurableTransportTests()
        f.bundle=self.b
        f.answers=own.developer_submissions(self.b)
        f.reqs,_=d.frozen_requests(self.b)
        if alternate or noncontrol:
            response=json.loads(f.answers["I_NATIVE"])
            response["edits"][0]["text"]=(e.ALT_CONTROL if alternate else e.ALT_CONTROL.replace(b"3.3",b"3.2")).decode()
            f.answers["I_NATIVE"]=d.render(response).encode()
        if wrong_xml:f.answers["D_MANAGED"]=f.answers["D_MANAGED"].replace(b"3.3",b"3.2")
        return f.fixture(mode=mode)

    def complete(self,path,**kwargs):
        tr,calls=self.transport(**kwargs)
        try:
            for a in p.ORDER:d.rehearse_next(d.Ledger(path,self.b),tr)
            self.assertEqual(len(calls),6)
            return d.Ledger(path,self.b)
        finally:tr.close()

    def test_both_xml_artifacts_exact_receipt_and_no_reexecution(self):
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3"
            l=self.complete(path)
            for arm in ("D_FULL","D_MANAGED"):
                result=e.evaluate_once(l,arm)
                self.assertEqual(result["state"],"PASS",result)
                l=d.Ledger(path,self.b)
                dest=Path(t)/(arm+".ifc")
                self.assertEqual(e.export_graded(l,arm,dest),result["result_sha256"])
                with self.assertRaises(FileExistsError):e.export_graded(l,arm,dest)
                with self.assertRaises(TextSubmissionBlocked):e.evaluate_once(l,arm)
            self.assertEqual(l.snapshot()["accounted_hypothetical_micro_usd"],32400)

    def test_wrong_xml_noncontrol_python_and_no_export(self):
        with TemporaryDirectory() as t:
            l=self.complete(Path(t)/"run.sqlite3",wrong_xml=True,noncontrol=True)
            r=e.evaluate_once(l,"D_MANAGED")
            self.assertEqual(r["state"],"REJECTED",r)
            r=e.evaluate_once(l,"I_NATIVE")
            self.assertEqual(r["state"],"BLOCKED",r)
            self.assertEqual(r["report"]["evaluation"]["status"],"BLOCKED_NONCONTROL_PYTHON")
            self.assertFalse(r["report"]["evaluation"]["candidate_executed"])
            for arm in ("D_MANAGED","I_NATIVE"):
                with self.assertRaises(TextSubmissionBlocked):e.export_graded(l,arm,Path(t)/"bad.ifc")
            self.assertFalse((Path(t)/"bad.ifc").exists())

    def test_artifact_corruption_and_receipt_mismatch(self):
        for kind in ("body","receipt"):
            with self.subTest(kind=kind),TemporaryDirectory() as t:
                path=Path(t)/"run.sqlite3";l=self.complete(path)
                with closing(sqlite3.connect(path)) as c:
                    if kind=="body":c.execute("UPDATE response_artifacts SET body=? WHERE arm='D_FULL'",(b"{}",))
                    else:
                        row=json.loads(c.execute("SELECT receipt FROM slots WHERE arm='D_FULL'").fetchone()[0])
                        row["final_sha256"]="0"*64
                        c.execute("UPDATE slots SET receipt=? WHERE arm='D_FULL'",(json.dumps(row),))
                    c.commit()
                with self.assertRaises(TextSubmissionBlocked):
                    e.evaluate_once(l,"D_FULL")

    def test_export_rejects_result_and_report_corruption(self):
        for kind in ("result","report","receipt"):
            with self.subTest(kind=kind),TemporaryDirectory() as t:
                path=Path(t)/"run.sqlite3";l=self.complete(path)
                self.assertEqual(e.evaluate_once(l,"D_FULL")["state"],"PASS")
                summary=l.snapshot()
                self.assertEqual(len(summary["response_artifacts"]),3)
                self.assertEqual(summary["evaluation_artifacts"][0]["state"],"PASS")
                self.assertNotIn("body",summary["response_artifacts"][0])
                self.assertNotIn("result",summary["evaluation_artifacts"][0])
                with closing(sqlite3.connect(path)) as c:
                    if kind=="result":c.execute("UPDATE evaluation_artifacts SET result=? WHERE arm='D_FULL'",(b"tampered",))
                    elif kind=="report":
                        row=json.loads(c.execute("SELECT report FROM evaluation_artifacts WHERE arm='D_FULL'").fetchone()[0])
                        row["final_sha256"]="0"*64
                        c.execute("UPDATE evaluation_artifacts SET report=? WHERE arm='D_FULL'",(json.dumps(row),))
                    else:
                        row=json.loads(c.execute("SELECT receipt FROM slots WHERE arm='D_FULL'").fetchone()[0])
                        row["final_sha256"]="0"*64
                        c.execute("UPDATE slots SET receipt=? WHERE arm='D_FULL'",(json.dumps(row),))
                    c.commit()
                with self.assertRaises(TextSubmissionBlocked):e.export_graded(l,"D_FULL",Path(t)/"bad.ifc")
                self.assertFalse((Path(t)/"bad.ifc").exists())

    def test_invalid_response_and_inflight_evaluation_no_replay(self):
        with TemporaryDirectory() as t:
            l=self.complete(Path(t)/"run.sqlite3",mode="invalid_text")
            with self.assertRaises(TextSubmissionBlocked):e.evaluate_once(l,"D_FULL")
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3";l=self.complete(path)
            with l._tx() as (c,_):
                sha=c.execute("SELECT body_sha FROM response_artifacts WHERE arm='D_FULL'").fetchone()[0]
                c.execute("INSERT INTO evaluation_artifacts(arm,response_body_sha,state) VALUES(?,?,?)",
                          ("D_FULL",sha,"EVALUATION_IN_FLIGHT"))
            l=d.Ledger(path,self.b)
            with self.assertRaises(TextSubmissionBlocked):e.evaluate_once(l,"D_FULL")
            with self.assertRaises(TextSubmissionBlocked):e.export_graded(l,"D_FULL",Path(t)/"bad.ifc")

    @unittest.skipUnless(os.environ.get("OWN_ACTUAL_DOCKER_CONTROL")=="1","explicit local Docker control opt-in")
    def test_three_arm_alternate_native_actual_isolation(self):
        with TemporaryDirectory() as t:
            path=Path(t)/"run.sqlite3";l=self.complete(path,alternate=True)
            for a in p.ORDER:
                r=e.evaluate_once(l,a)
                self.assertEqual(r["state"],"PASS",r)
                print("BOUND_ACTUAL_CONTROL",a,r["result_sha256"],
                      r["report"]["final_sha256"],flush=True)
                if a=="I_NATIVE":self.assertTrue(r["report"]["evaluation"]["native_worker_isolation_verified"])
                l=d.Ledger(path,self.b)
                e.export_graded(l,a,Path(t)/(a+".ifc"))
            from src.runner.own_common_evaluator import records
            import ifcopenshell
            models=[records(ifcopenshell.open(str(Path(t)/(a+".ifc")))) for a in p.ORDER]
            self.assertEqual(models[0],models[1]);self.assertEqual(models[1],models[2])
            self.assertEqual(len(models[0]),138)
            print("BOUND_TYPED_GRAPH_EQUAL",len(models[0]),flush=True)

if __name__=="__main__":unittest.main()
