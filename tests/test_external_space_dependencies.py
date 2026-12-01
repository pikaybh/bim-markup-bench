"""Source-only prospective P1 dependency controls. No task answers or LLM."""
import unittest,math,json
from pathlib import Path
from tempfile import TemporaryDirectory
import ifcopenshell
import ifcopenshell.util.unit
from lxml import etree
from tests.test_external_managed_state import source_for,encode
from src.runtime.managed_projected_state import project_managed_state,Q
from src.runtime.external_source_delta import digest,records,findings
from src.runtime.external_managed_state import compile_managed_external,ManagedEditBlocked
from src.runtime.standalone_ifc_graph import _write_exact_native

class DependencyControls(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def edit(self,p):
        sha=digest(p.read_bytes());return sha,etree.fromstring(project_managed_state(p,source_sha=sha))
    def compile(self,p,r,name):
        sha=digest(p.read_bytes());out=self.root/(name+".ifc")
        q=compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertEqual(q["introduced_or_changed_findings"],0)
        self.assertTrue(q["reprojected_graph_equal"]);self.assertEqual(digest(p.read_bytes()),sha)
        print("CONTROL",name,json.dumps(q,sort_keys=True),flush=True)
        return out,q
    def test_original_boundary_space_delete(self):
        for prefix in ("2b717cd6c3d9","4edfd5c016bf","ea1a4dcb18c6"):
            p=source_for(prefix);sha,r=self.edit(p);before=ifcopenshell.open(str(p))
            # Source-only selection: first projected Space with no contained/dependent products.
            candidates=[n for n in r[0] if n.tag==Q+"Space" and not before.by_guid(n.get("ifcGuid")).ContainsElements
                and not any(x.is_a("IfcObjectPlacement") for x in before.get_inverse(before.by_guid(n.get("ifcGuid")).ObjectPlacement))]
            self.assertTrue(candidates);n=candidates[0];guid=n.get("ifcGuid");local=n.get("id")
            room=before.by_guid(guid);owned={x.GlobalId for x in room.BoundedBy}
            otherbounds={x.GlobalId:str(x) for x in before.by_type("IfcRelSpaceBoundary") if x.GlobalId not in owned}
            types={x.GlobalId:str(x) for x in before.by_type("IfcSpaceType")}
            r[0].remove(n)
            for e in list(r[1]):
                if e.get("space")==local:r[1].remove(e)
            out,q=self.compile(p,r,"delete_"+prefix);after=ifcopenshell.open(str(out))
            self.assertEqual(q["dependencies"]["removed_boundaries"],len(owned))
            self.assertEqual({x.GlobalId:str(x) for x in after.by_type("IfcRelSpaceBoundary")},otherbounds)
            self.assertEqual({x.GlobalId:str(x) for x in after.by_type("IfcSpaceType")},types)
            self.assertEqual({x.GlobalId for x in before.by_type("IfcProduct")}-{guid},{x.GlobalId for x in after.by_type("IfcProduct")})
    def test_original_metadata_resize(self):
        p=source_for("88de67de1f28");sha,r=self.edit(p);n=r.find(".//"+Q+"Space");guid=n.get("ifcGuid")
        before=ifcopenshell.open(str(p));room=before.by_guid(guid);meta={x.id():str(x) for x in before.get_inverse(room)}
        n.set("height",str(float(n.get("height"))+0.1))
        out,q=self.compile(p,r,"metadata_resize")
        after=ifcopenshell.open(str(out));self.assertEqual(meta,{x.id():str(x) for x in after.get_inverse(after.by_guid(guid))})
        self.assertEqual(q["dependencies"]["type_links_preserved"],1)
        self.assertGreater(q["dependencies"]["property_links_preserved"],0)
        self.assertGreater(q["dependencies"]["layer_links_preserved"],0)
    def quantity_source(self,invalid=False,shared=False):
        p=source_for("88de67de1f28");sha,r=self.edit(p);n=r.find(".//"+Q+"Space")
        m=ifcopenshell.open(str(p));room=m.by_guid(n.get("ifcGuid"))
        w,d,h=map(float,(n.get("width"),n.get("depth"),n.get("height")))
        quantities=tuple(m.create_entity(cls,Name=name,**{attr:val}) for cls,name,attr,val in (
            ("IfcQuantityArea","GrossFloorArea","AreaValue",w*d+(1 if invalid else 0)),
            ("IfcQuantityVolume","GrossVolume","VolumeValue",w*d*h),
            ("IfcQuantityLength","Height","LengthValue",h)))
        q=m.create_entity("IfcElementQuantity",GlobalId=ifcopenshell.guid.new(),Name="Qto_SpaceBaseQuantities",Quantities=quantities)
        m.create_entity("IfcRelDefinesByProperties",GlobalId=ifcopenshell.guid.new(),RelatedObjects=(room,),RelatingPropertyDefinition=q)
        if shared:
            m.create_entity("IfcRelDefinesByProperties",GlobalId=ifcopenshell.guid.new(),RelatedObjects=(m.by_type("IfcColumn")[0],),RelatingPropertyDefinition=q)
        units=m.by_type("IfcProject")[0].UnitsInContext
        for typ,name in (("AREAUNIT","SQUARE_METRE"),("VOLUMEUNIT","CUBIC_METRE")):
            if ifcopenshell.util.unit.get_project_unit(m,typ) is None:
                units.Units=tuple(units.Units)+(m.create_entity("IfcSIUnit",UnitType=typ,Name=name),)
        path=self.root/("qto_bad.ifc" if invalid else "qto_shared.ifc" if shared else "qto.ifc")
        _write_exact_native(m,path,force_exact=True)
        return path,q.GlobalId
    def test_exact_qto_recalculation(self):
        p,guid=self.quantity_source();sha,r=self.edit(p);n=r.find(".//"+Q+"Space")
        n.set("width",str(float(n.get("width"))+1));n.set("height",str(float(n.get("height"))+.5))
        w,d,h=map(float,(n.get("width"),n.get("depth"),n.get("height")))
        out,q=self.compile(p,r,"qto_resize");after=ifcopenshell.open(str(out));a=after.by_guid(guid)
        values={x.Name:float(x[3]) for x in a.Quantities}
        self.assertEqual(q["dependencies"]["quantity_updates"],3)
        for k,v in {"GrossFloorArea":w*d,"GrossVolume":w*d*h,"Height":h}.items():self.assertAlmostEqual(values[k],v,places=7)
    def test_unsafe_quantities_rejected(self):
        for bad,shared in ((True,False),(False,True)):
            p,_=self.quantity_source(invalid=bad,shared=shared);sha,r=self.edit(p)
            n=r.find(".//"+Q+"Space");n.set("height",str(float(n.get("height"))+.5))
            out=self.root/"rejected.ifc"
            with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),out,source_sha=sha)
            self.assertFalse(out.exists());self.assertEqual(digest(p.read_bytes()),sha)
    def test_boundary_resize_and_dependent_delete_rejected(self):
        p=source_for("2b717cd6c3d9");sha,r=self.edit(p)
        n=r.find(".//"+Q+"Space");n.set("height","4")
        out=self.root/"rejected.ifc"
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertFalse(out.exists())
        p=source_for("bc30a74d2fa7");sha,r=self.edit(p);m=ifcopenshell.open(str(p))
        n=next(n for n in r[0] if n.tag==Q+"Space" and m.by_guid(n.get("ifcGuid")).ContainsElements)
        r[0].remove(n)
        for e in list(r[1]):
            if e.get("space")==n.get("id"):r[1].remove(e)
        with self.assertRaises(ManagedEditBlocked):compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertFalse(out.exists())
if __name__=="__main__":unittest.main()
