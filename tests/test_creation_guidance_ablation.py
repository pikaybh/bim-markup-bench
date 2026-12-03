"""Offline tests for a frozen prospective paired design; no model calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
import copy,json,unittest
from collections import Counter
from lxml import etree
from tools import creation_guidance_ablation as a
from tools.own_crud_cohort_candidate import prepare,guid
from tests.test_object_graph_crud_controls import authored_wall
from tools.calibrate_own_crud_cohort import envelope,xml
from tests.oracles.python.independent_ifc_oracle import manual_ifc_reference
from src.runner.one_shot_text_transport import digest
from src.runner.own_crud_native_core import evaluate_native
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument,editable_document
from src.runtime.managed_projected_state import Q as MQ

PIN="a5c5cffc2bd4f60b47bff781f6ead373454fe84276e9a35687afa3a6db2f061e"
class AblationTests(unittest.TestCase):
    def test_frozen_roster_and_request_differences(self):
        raw=a.MANIFEST.read_bytes()
        self.assertEqual(digest(raw),PIN)
        m=json.loads(raw)
        with TemporaryDirectory() as t:
            entries,reqs=a.build_inputs(Path(t))
            for e,frozen in zip(entries,m["cases"],strict=True):
                for k in ("source_sha256","case_spec_sha256","order"):self.assertEqual(e[k],frozen[k])
                for cell,r in e["cells"].items():
                    self.assertTrue(all(frozen["cells"][cell][k]==v for k,v in r.items()))
                for arm in a.own.ARMS:
                    x,y=[copy.deepcopy(reqs[e["task_id"]+"/"+v+"/"+arm]) for v in ("baseline","clarified")]
                    p,q=json.loads(x.pop("input")),json.loads(y.pop("input"))
                    self.assertEqual(x,y)
                    self.assertEqual(q["shared"]["source_text"].pop("creation_identity_clarification.md"),a.clarified.GUIDE.read_bytes().decode())
                    self.assertEqual(q["shared"]["source_catalog"].pop()["sha256"],a.GUIDE_SHA)
                    q["shared"]["guidance"]=p["shared"]["guidance"]
                    self.assertEqual(p,q)
        self.assertEqual(len(reqs),36)
        self.assertEqual(m["total_reserve_micro"],270000)
        self.assertFalse(m["live_launch_allowed"])
    def test_all_six_sources_native_feasibility(self):
        # Guidance variants share the same compiler; one developer control
        # per representation per task suffices. These are not LLM slots.
        for case in a.cases():
            with self.subTest(task=case["id"]),TemporaryDirectory() as t:
                path=Path(t);source,b=prepare(case,path)
                full,_=authored_wall(b.base("D_FULL"),guid(case,"new-wall"),**case["create"])
                root=etree.fromstring(b.base("D_MANAGED"));els=root.find(MQ+"Elements")
                x,y,z=case["create"]["origin"]
                etree.SubElement(els,MQ+"Wall",id="new_wall",level=els[0].get("level"),
                  x1=str(x),y1=str(y),z1=str(z),x2=str(x+case["create"]["length"]),
                  y2=str(y),z2=str(z),height=str(case["create"]["height"]),
                  thickness=str(case["create"]["thickness"]))
                for arm,raw in (("D_FULL",full),("D_MANAGED",xml(root))):
                    doc=OfflineDeclarativeDocument(arm,source,source_sha=b.source_sha)
                    doc.submit(envelope(arm,doc.base,editable_document(arm,raw)))
                    dest=path/(arm+".ifc");doc.compile_accepted(dest)
                    self.assertEqual(evaluate_native(case,source,dest,b.source_sha)["status"],"OWN_CRUD_NATIVE_PASS")
                import ifcopenshell
                f=ifcopenshell.open(str(source))
                dest=path/"I_NATIVE.ifc"
                manual_ifc_reference(source,dest,"CREATE_WALL",new_guid=guid(case,"new-wall"),
                    storey_guid=f.by_type("IfcBuildingStorey")[0].GlobalId,
                    start=(x,y,z),end=(x+case["create"]["length"],y,z),
                    height=case["create"]["height"],thickness=case["create"]["thickness"])
                self.assertEqual(evaluate_native(case,source,dest,b.source_sha)["status"],"OWN_CRUD_NATIVE_PASS")
                self.assertEqual(digest(source.read_bytes()),b.source_sha)
if __name__=="__main__":unittest.main()
