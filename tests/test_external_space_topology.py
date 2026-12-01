"""Native controls for state-derived external Space topology, not benchmark answers."""
import json,unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import numpy as np
import ifcopenshell
from lxml import etree
from tests.test_external_managed_state import source_for,encode
from src.runtime.managed_projected_state import project_managed_state,Q
from src.runtime.external_managed_state import compile_managed_external,ManagedEditBlocked
from src.runtime.external_source_delta import digest,records
from src.runtime.space_partition_preflight import _exact_box,_surface_polygon

class TopologyControls(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name)
    def edit(self,p):
        sha=digest(p.read_bytes());return sha,etree.fromstring(project_managed_state(p,source_sha=sha))
    def run_edit(self,p,r,name):
        sha=digest(p.read_bytes());out=self.root/(name+".ifc")
        q=compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertTrue(q["reprojected_graph_equal"]);self.assertEqual(q["introduced_or_changed_findings"],0)
        self.assertEqual(digest(p.read_bytes()),sha)
        print("CONTROL",name,json.dumps(q,sort_keys=True),flush=True)
        return out,q
    def physical(self,axis,with_openings=False):
        p=source_for("4edfd5c016bf");sha,r=self.edit(p);m=ifcopenshell.open(str(p))
        n=min((n for n in r[0] if n.tag==Q+"Space" and
            any(b.RelatedBuildingElement.is_a() in ("IfcDoor","IfcWindow") for b in m.by_guid(n.get("ifcGuid")).BoundedBy)==with_openings),
            key=lambda n:float(n.get("width")))
        room=m.by_guid(n.get("ifcGuid"));local=n.get("id");oldguid=room.GlobalId
        a=np.array([float(n.get(k)) for k in ("x","y","z")]);dims=np.array([float(n.get(k)) for k in ("width","depth","height")])
        b=a+dims;cut=float((a[axis]+b[axis])/2);thick=.15
        low=cut-thick/2;high=cut+thick/2
        wh=b.copy();wh[axis]=low;fl=a.copy();fl[axis]=high
        field=("width","depth")[axis];coord=("x","y")[axis]
        n.set(field,format(low-a[axis],".9f"))
        attrs={k:n.get(k) for k in ("level","x","y","z","width","depth","height")}
        attrs[coord]=format(high,".9f");attrs[field]=format(b[axis]-high,".9f")
        etree.SubElement(r[0],Q+"Space",id="new_part",**attrs)
        # Wall axis is the lower local-Y face (not the centerline).
        start=a.copy();end=a.copy()
        start[axis]=end[axis]=high if axis==0 else low;end[1-axis]=b[1-axis]
        etree.SubElement(r[0],Q+"Wall",id="new_divider",level=n.get("level"),
            **{k:format(v,".9f") for k,v in zip(("x1","y1","z1","x2","y2","z2"),[*start,*end])},
            height=n.get("height"),thickness=str(thick))
        # Compute declared wall endpoints directly from original full-face geometry.
        projected={e.get("ifcGuid"):e.get("id") for e in r[0] if e.get("ifcGuid")}
        near=set();far=set()
        for rel in room.BoundedBy:
            if not rel.RelatedBuildingElement.is_a("IfcWall"):continue
            lo,hi,flat,normal=_surface_polygon(room,rel);target=projected.get(rel.RelatedBuildingElement.GlobalId)
            if not target:continue
            if lo[axis]<low-1e-6:near.add(target)
            if hi[axis]>high+1e-6:far.add(target)
        for e in list(r[1]):
            if e.tag==Q+"SpaceBoundary" and e.get("space")==local:r[1].remove(e)
        for sid,ids in ((local,near),( "new_part",far)):
            for target in sorted(ids|{"new_divider"}):etree.SubElement(r[1],Q+"SpaceBoundary",space=sid,element=target,kind="PHYSICAL")
        return p,r,oldguid,room,a,b,axis,low,high
    def test_physical_split_two_axes(self):
        for axis in (0,1):
            p,r,oldguid,room,a,b,axis,low,high=self.physical(axis)
            before=ifcopenshell.open(str(p));oldbounds={x.GlobalId:str(x) for x in before.by_type("IfcRelSpaceBoundary") if x.RelatingSpace.GlobalId!=oldguid}
            out,q=self.run_edit(p,r,"split_"+str(axis));m=ifcopenshell.open(str(out))
            self.assertEqual(q["operation"],"PARTITION_SPACE_PHYSICAL")
            self.assertEqual(q["dependencies"]["source_boundary_count"],6)
            self.assertEqual(q["dependencies"]["result_boundary_count"],12)
            self.assertTrue(q["dependencies"]["source_full_shell"])
            far=next(e for e in m.by_type("IfcSpace") if e.GlobalId not in {x.GlobalId for x in before.by_type("IfcSpace")})
            old=m.by_guid(oldguid)
            self.assertAlmostEqual(_exact_box(old,kind="IfcSpace")[1][axis],low,places=6)
            self.assertAlmostEqual(_exact_box(far,kind="IfcSpace")[0][axis],high,places=6)
            self.assertEqual({x.GlobalId:str(x) for x in m.by_type("IfcRelSpaceBoundary") if x.RelatingSpace.GlobalId not in {old.GlobalId,far.GlobalId}},oldbounds)
            # Independent rectangular face shell proof: six full face rectangles,
            # outward normals and exact projected extent for each result space.
            for e in (old,far):
                lo,hi=_exact_box(e,kind="IfcSpace");seen=set()
                for rel in e.BoundedBy:
                    l,h,ax,norm=_surface_polygon(e,rel);side=int(norm[ax]>0)
                    self.assertAlmostEqual(l[ax],(lo,hi)[side][ax],places=6)
                    other=[i for i in range(3) if i!=ax]
                    np.testing.assert_allclose(l[other],lo[other],atol=1e-6,rtol=0)
                    np.testing.assert_allclose(h[other],hi[other],atol=1e-6,rtol=0)
                    seen.add((ax,side))
                self.assertEqual(seen,{(ax,side) for ax in range(3) for side in (0,1)})
    def test_logical_split_merge(self):
        p=source_for("88de67de1f28");sha,r=self.edit(p);n=r.find(".//"+Q+"Space");guid=n.get("ifcGuid")
        width=float(n.get("width"));x=float(n.get("x"));n.set("width",str(width/2))
        attrs={k:n.get(k) for k in ("level","x","y","z","width","depth","height")}
        attrs["x"]=str(x+width/2)
        etree.SubElement(r[0],Q+"Space",id="new_zone",**attrs)
        a,q=self.run_edit(p,r,"logical_split");self.assertEqual(q["operation"],"PARTITION_SPACE_LOGICAL")
        sha,r=self.edit(a);n=next(e for e in r[0] if e.tag==Q+"Space" and e.get("ifcGuid")==guid)
        far=next(e for e in r[0] if e.tag==Q+"Space" and e.get("ifcGuid")!=guid)
        n.set("width",str(width));r[0].remove(far)
        b,q=self.run_edit(a,r,"logical_merge");self.assertEqual(q["operation"],"MERGE_SPACES_LOGICAL")
        original=ifcopenshell.open(str(p));final=ifcopenshell.open(str(b))
        self.assertEqual({e.GlobalId for e in original.by_type("IfcRoot")},{e.GlobalId for e in final.by_type("IfcRoot")})
        lo,hi=_exact_box(original.by_guid(guid),kind="IfcSpace");l,h=_exact_box(final.by_guid(guid),kind="IfcSpace")
        np.testing.assert_allclose(lo,l,atol=1e-6,rtol=0);np.testing.assert_allclose(hi,h,atol=1e-6,rtol=0)
    def test_gap_and_missing_boundary_rejected(self):
        p,r,*_=self.physical(0);sha=digest(p.read_bytes());out=self.root/"reject.ifc"
        far=r.find(".//"+Q+"Space[@id='new_part']");far.set("width",str(float(far.get("width"))-.01))
        with self.assertRaises(ValueError):compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertFalse(out.exists());self.assertEqual(digest(p.read_bytes()),sha)
        p,r,*_=self.physical(0);e=r.find(".//"+Q+"SpaceBoundary[@space='new_part'][@element='new_divider']")
        r[1].remove(e)
        with self.assertRaises(ValueError):compile_managed_external(p,encode(r),out,source_sha=sha)
        self.assertFalse(out.exists())

    def test_opening_boundary_preservation(self):
        p,r,oldguid,room,a,b,axis,low,high=self.physical(1,with_openings=True)
        before=ifcopenshell.open(str(p))
        orig={rel.GlobalId:(rel.RelatedBuildingElement.GlobalId,_surface_polygon(room,rel))
            for rel in room.BoundedBy if rel.RelatedBuildingElement.is_a() in ("IfcDoor","IfcWindow")}
        self.assertEqual(len(orig),2)
        out,q=self.run_edit(p,r,"split_with_openings");m=ifcopenshell.open(str(out))
        self.assertEqual(q["dependencies"]["source_boundary_count"],8)
        self.assertEqual(q["dependencies"]["result_boundary_count"],14)
        for guid,(element,face) in orig.items():
            rel=m.by_guid(guid);self.assertEqual(rel.RelatedBuildingElement.GlobalId,element)
            now=_surface_polygon(rel.RelatingSpace,rel)
            self.assertEqual(now[2],face[2])
            for i in (0,1,3):np.testing.assert_allclose(now[i],face[i],atol=1e-6,rtol=0)
        p,r,*_=self.physical(0,with_openings=True)
        out=self.root/"opening_collision.ifc"
        with self.assertRaises(ValueError):compile_managed_external(p,encode(r),out,source_sha=digest(p.read_bytes()))
        self.assertFalse(out.exists())

if __name__=="__main__":unittest.main()
