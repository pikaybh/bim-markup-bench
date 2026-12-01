import unittest,json
from tempfile import TemporaryDirectory
from pathlib import Path
from tools import exact_text_replacement_candidate as v
from tools import creation_guidance_isolated_controls as controls
from tools import creation_guidance_ablation as a
from tools import audit_creation_guidance_failures as audit
from tools import analyze_creation_guidance_actual as analysis
from src.runner.one_shot_text_transport import digest,TextSubmissionBlocked,FILES,apply_text_submission
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument,editable_document
from lxml import etree

def submit(base,edits,arm="D_FULL"):
    return json.dumps({"filename":FILES[arm],"base_sha256":digest(base),"edits":edits}).encode()

class ExactTextTests(unittest.TestCase):
    def test_literal_anchors(self):
        base=b'<Objects>\n  <Wall id="1"/>\n</Objects>\n<Resources>\n</Resources>\n'
        edits=[{"old":"</Resources>","new":'<Resource id="2"/>\n</Resources>'},
               {"old":'<Wall id="1"/>',"new":'<Wall id="1" height="3"/> '}]
        out=v.apply("D_FULL",base,submit(base,edits),expected_base_sha=digest(base))
        self.assertIn(b'<Resource id="2"/>\n</Resources>',out)
        self.assertIn(b'height="3"',out)
        self.assertEqual(base.count(b'<Resource id'),0)
    def test_reject_ambiguous_missing_overlap(self):
        base=b"abc abc\nunique\n"
        for edits in ([{"old":"abc","new":"x"}],[{"old":"missing","new":"x"}],
                      [{"old":"unique","new":"x"},{"old":"ique","new":"y"}],
                      [{"old":"","new":"x"}],[{"old":"unique","new":"unique"}]):
            with self.subTest(edits=edits),self.assertRaises(TextSubmissionBlocked):
                v.apply("D_FULL",base,submit(base,edits),expected_base_sha=digest(base))
    def test_stale_and_wrong_file(self):
        base=b"unique"
        raw=submit(base,[{"old":"unique","new":"changed"}])
        with self.assertRaises(TextSubmissionBlocked):
            v.apply("D_FULL",base,raw,expected_base_sha="0"*64)
        with self.assertRaises(TextSubmissionBlocked):
            v.apply("I_NATIVE",b"",raw,expected_base_sha=digest(b""))
    def test_no_repair_or_schema_relaxation(self):
        base=b"<root>\n</root>\n"
        raw=submit(base,[{"old":"</root>","new":"</wrong>"}])
        self.assertEqual(v.apply("D_FULL",base,raw,expected_base_sha=digest(base)),b"<root>\n</wrong>\n")
    def test_python_empty_literal(self):
        code=b'import ifcopenshell\n'
        raw=submit(b"",[{"old":"","new":code.decode()}],"I_NATIVE")
        self.assertEqual(v.apply("I_NATIVE",b"",raw,expected_base_sha=digest(b"")),code)
    def test_six_source_developer_control_parity(self):
        from tools.calibrate_own_crud_cohort import envelope,xml
        from tools.own_crud_cohort_candidate import guid
        from tests.test_object_graph_crud_controls import authored_wall
        from src.runtime.managed_projected_state import Q as MQ
        with TemporaryDirectory() as t:
            for case in a.cases():
                folder=Path(t)/case["id"];folder.mkdir()
                source,bundle=a.prepare(case,folder)
                for arm in ("D_FULL","D_MANAGED","I_NATIVE"):
                    with self.subTest(case=case["id"],arm=arm):
                        base=bundle.base(arm)
                        if arm=="I_NATIVE":final=controls.control_script(case)
                        elif arm=="D_FULL":
                            raw,_=authored_wall(base,guid(case,"new-wall"),**case["create"])
                            final=editable_document(arm,raw)
                        else:
                            root=etree.fromstring(base);els=root.find(MQ+"Elements")
                            x,y,z=case["create"]["origin"]
                            etree.SubElement(els,MQ+"Wall",id="new_wall",level=els[0].get("level"),
                                x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),
                                y2=str(y),z2=str(z),height=str(case["create"]["height"]),
                                thickness=str(case["create"]["thickness"]))
                            final=editable_document(arm,xml(root))
                        old=apply_text_submission(arm,base,envelope(arm,base,final))
                        new=v.apply(arm,base,v.envelope_for_control(arm,base,final),expected_base_sha=digest(base))
                        self.assertEqual(old,new)
                        if arm!="I_NATIVE":
                            doc=OfflineDeclarativeDocument(arm,source,source_sha=bundle.source_sha)
                            self.assertEqual(doc.submit(envelope(arm,base,new)).final_bytes,final)
    def test_frozen_audit(self):
        raw=audit.REPORT.read_bytes()
        self.assertEqual(digest(raw),"880105a2455b41fe783f4c3162f3ff393470742a761f83f18b084e8dbf67df65")
        r=json.loads(raw)
        self.assertEqual(r["slots_with_position_evidence"],10)
        self.assertEqual(r["rejected_slots_examined"],16)
        self.assertEqual(r["affected_slots_by_kind"]["LEGACY_LEVELS_SECTION_AUTHORED"],2)
        self.assertEqual(r["evaluation_sha256"],analysis.EVALUATION_SHA)
        self.assertFalse(r["candidate_repair"])
if __name__=="__main__":unittest.main()
