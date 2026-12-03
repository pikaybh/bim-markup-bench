import unittest
from tools import select_external_unseen_candidate as s
def row(i,op,source,ref):
    return {"task_id":i,"operation":op,"source":source,"ref":ref,"category":"direct","scene":"scene:A"}
class Selection(unittest.TestCase):
    def test_alias_and_cache(self):
        rows=[row("old","create","simple/task001-create-input.ifc","simple/task001-create-ground-truth.ifc"),
              row("alias","delete","simple/task001-delete-input.ifc","simple/other.ifc"),
              row("chain","update","simple/other.ifc","simple/third.ifc"),
              row("cache","create","simple/fourth.ifc","simple/fifth.ifc"),
              row("fresh","update","simple/sixth.ifc","simple/seventh.ifc")]
        files={p:100 for r in rows for p in (r["source"],r["ref"])}
        q=s.select(rows,files,{"old"},{s.sha("simple/fifth.ifc".encode())})
        self.assertEqual(q["eligible_task_ids"],["fresh"])
        self.assertEqual(q["status_counts"],{"HISTORICAL_PILOT":1,"EXPOSURE_COMPONENT":3,"METADATA_CANDIDATE":1})
        self.assertFalse(q["target_met"])
    def test_balanced_unique_and_deterministic(self):
        rows=[row(f"{op}-{i}",op,f"simple/a{i}.ifc",f"simple/b{i}.ifc") for i in range(10) for op in s.OPS]
        files={p:100 for r in rows for p in (r["source"],r["ref"])}
        q=s.select(rows,files,set(),set())
        self.assertTrue(q["target_met"])
        self.assertEqual(q["selected_distinct_proxy_components"],9)
        self.assertEqual(q["selected_by_operation"],{op:3 for op in s.OPS})
        self.assertEqual(q,s.select(rows[::-1],dict(reversed(list(files.items()))),set(),set()))
    def test_size_and_unknown_cache(self):
        rows=[row("a","create","simple/a.ifc","simple/b.ifc")]
        files={"simple/a.ifc":s.SOURCE_CAP+1,"simple/b.ifc":1}
        self.assertEqual(s.select(rows,files,set(),set())["selected"],[])
        with self.assertRaises(ValueError):s.select(rows,files,set(),{"x"})
if __name__=="__main__":unittest.main()
