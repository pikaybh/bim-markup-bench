"""Prospective creation guidance calibration on a distinct OWN source.

Developer controls only. No model output repair, API, old result changes or
claim of improved model success.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,unittest,copy
from lxml import etree
from tools.own_crud_cohort_candidate import prepare,guid
from tools.calibrate_own_crud_cohort import envelope,xml
from tests.test_object_graph_crud_controls import authored_wall
from src.runner import creation_guidance_candidate as new
from src.runner import own_pilot_protocol_candidate as old
from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import digest
from src.runner.own_crud_native_core import evaluate_native
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument,editable_document
from src.runtime.managed_projected_state import Q as MQ

CASE={"id":"OWN-GUIDANCE-C-CAL-001","operation":"CREATE_WALL","label":"Courtyard",
      "walls":[("Boundary",(-6.,-2.,0.),4.,3.2,.28),("Screen",(2.,-1.,0.),2.,2.1,.16)],
      "create":{"origin":(4.,-5.,0.),"length":2.25,"height":2.95,"thickness":.18},
      "instruction":"On Level 1 create exactly one straight freestanding wall from (4,-5,0) to (6.25,-5,0) metres, 2.95 m high, 0.18 m thick toward positive Y. Preserve all existing native records except necessary containment membership."}

class GuidanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder=Path(self.tmp.name)
        self.source,self.bundle=prepare(CASE,self.folder)

    def test_common_note_only_intervention(self):
        old_shared=None;new_shared=None
        for arm in own.ARMS:
            a,b=old.request(self.bundle,arm),new.request(self.bundle,arm)
            self.assertEqual({k:v for k,v in a.items() if k!="input"},
                             {k:v for k,v in b.items() if k!="input"})
            x,y=json.loads(a["input"]),json.loads(b["input"])
            self.assertEqual(x["treatment"],y["treatment"])
            if old_shared is None:old_shared=copy.deepcopy(x["shared"]);new_shared=copy.deepcopy(y["shared"])
            self.assertEqual(old_shared,x["shared"])
            self.assertEqual(new_shared,y["shared"])
            self.assertEqual(y["shared"]["source_text"].pop("creation_identity_clarification.md"),
                             new.GUIDE.read_bytes().decode())
            self.assertEqual(y["shared"]["source_catalog"].pop()["sha256"],digest(new.GUIDE.read_bytes()))
            y["shared"]["guidance"]=x["shared"]["guidance"]
            self.assertEqual(x,y)
            # Never mutate the baseline or shared objects used for comparisons.
            self.assertEqual(a,old.request(self.bundle,arm))

    def compile(self,arm,final,dest):
        session=OfflineDeclarativeDocument(arm,self.source,source_sha=self.bundle.source_sha)
        session.submit(envelope(arm,session.base,editable_document(arm,final)))
        session.compile_accepted(dest)
        return evaluate_native(CASE,self.source,dest,self.bundle.source_sha)

    def test_full_creation_and_duplicate_lifted_attributes(self):
        raw,_=authored_wall(self.bundle.base("D_FULL"),guid(CASE,"new wall"),**CASE["create"])
        grade=self.compile("D_FULL",raw,self.folder/"full.ifc")
        self.assertEqual(grade["status"],"OWN_CRUD_NATIVE_PASS")
        root=etree.fromstring(raw)
        wall=root[0][-1]
        rows={n.get("id"):n for n in root[1]}
        def resolve(node,attr):return rows[node.get(attr)[1:]]
        point=resolve(resolve(resolve(wall,"ObjectPlacement"),"RelativePlacement"),"Location")
        point.set("Coordinates",wall.get("localOrigin"))
        bad=self.folder/"bad-full.ifc"
        with self.assertRaisesRegex(ValueError,"Duplicate native/lifted value"):
            self.compile("D_FULL",xml(root),bad)
        self.assertFalse(bad.exists())
        del point.attrib["Coordinates"]
        shape=resolve(wall,"Representation")
        rep=rows[json.loads(shape.get("Representations"))[0][1:]]
        solid=rows[json.loads(rep.get("Items"))[0][1:]]
        solid.set("Depth",wall.get("extrusionDepth"))
        with self.assertRaisesRegex(ValueError,"Duplicate native/lifted value"):
            self.compile("D_FULL",xml(root),bad)
        self.assertFalse(bad.exists())

    def test_managed_creation_and_guid_rejection(self):
        root=etree.fromstring(self.bundle.base("D_MANAGED"))
        els=root.find(MQ+"Elements")
        x,y,z=CASE["create"]["origin"]
        wall=etree.SubElement(els,MQ+"Wall",id="new_courtyard_wall",level=els[0].get("level"),
            x1=str(x),y1=str(y),z1=str(z),x2=str(x+CASE["create"]["length"]),y2=str(y),z2=str(z),
            height=str(CASE["create"]["height"]),thickness=str(CASE["create"]["thickness"]))
        good=self.folder/"managed.ifc"
        self.assertEqual(self.compile("D_MANAGED",xml(root),good)["status"],"OWN_CRUD_NATIVE_PASS")
        wall.set("ifcGuid",guid(CASE,"invented"))
        bad=self.folder/"bad-managed.ifc"
        with self.assertRaisesRegex((ValueError,RuntimeError),"New XML object cannot self-assign"):
            self.compile("D_MANAGED",xml(root),bad)
        self.assertFalse(bad.exists())

if __name__=="__main__":unittest.main()
