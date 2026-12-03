"""Actual native IFC controls for the compact v0.1 managed-state variant.

No provider, GT, newly acquired input, or original benchmark score.
The existing full projection is NOT a self-contained D_FULL representation.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lxml import etree

from src.runtime.managed_projected_state import (
    Q, ManagedStateBlocked, project_managed_state,
    compact_from_projected_final_state, restore_projected_final_state,
    compile_managed_state,
)
from src.runtime.ifc_projection import project_ifc
from src.runtime.compiler import compile_declarative_xml
from src.runtime.markup_normal_form import semantic_digest
from src.direct_markup.agent_runner import TrustedCompilationController
from src.evaluation.first_pilot_release_preflight import run_first_pilot_preflight
from src.evaluation.three_case_source_rubric import score_source_relative
from tests.oracles.python.independent_ifc_checker import parity_report
from tests.test_compiler import SOURCE, insert_new_straight_wall


def encode(root):
    return etree.tostring(root,encoding="utf-8",xml_declaration=True)


def mutation_semantics(report):
    # Source line numbers describe different source document layouts only.
    # All semantic mutation fields, including derived native GUIDs, must match.
    return tuple((x.operation,x.xml_id,x.ifc_guid,x.changed_fields,x.reason)
                 for x in report.operations)


class ManagedProjectedStateTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)
        self.digest=sha256(SOURCE.read_bytes()).hexdigest()
        self.full=project_ifc(SOURCE).xml
        self.managed=project_managed_state(SOURCE,source_sha=self.digest)

    def restore(self,raw):
        return restore_projected_final_state(SOURCE,raw,source_sha=self.digest)

    def test_noop_real_native_ifc_is_identical(self):
        self.assertEqual(semantic_digest(self.restore(self.managed)),semantic_digest(self.full))
        dest=self.folder/"noop.ifc"
        report=compile_managed_state(SOURCE,self.managed,dest,source_sha=self.digest)
        self.assertTrue(report.write_committed)
        self.assertEqual(dest.read_bytes(),SOURCE.read_bytes())

    def test_independently_edited_managed_wall_height_matches_full(self):
        doc=etree.fromstring(self.managed)
        wall=doc.find(".//"+Q+"Wall")
        wall.set("height","3.3")
        managed=encode(doc)
        full=etree.fromstring(self.full)
        full.find(".//"+Q+"Wall").set("height","3.3")
        d,m=self.folder/"full.ifc",self.folder/"compact.ifc"
        a=compile_declarative_xml(SOURCE,encode(full),d)
        b=compile_managed_state(SOURCE,managed,m,source_sha=self.digest)
        self.assertEqual([x.operation for x in a.operations],["UPDATE_WALL_HEIGHT"])
        self.assertEqual(mutation_semantics(a),mutation_semantics(b))
        self.assertTrue(parity_report(d,m)["parity"])
        self.assertEqual(sha256(SOURCE.read_bytes()).hexdigest(),self.digest)

    def test_create_real_native_wall_and_refuse_overwrite(self):
        full=insert_new_straight_wall(self.full)
        compact=compact_from_projected_final_state(SOURCE,full,source_sha=self.digest)
        d,m=self.folder/"full.ifc",self.folder/"compact.ifc"
        a=compile_declarative_xml(SOURCE,full,d)
        b=compile_managed_state(SOURCE,compact,m,source_sha=self.digest)
        self.assertEqual([x.operation for x in b.operations],["CREATE_WALL"])
        self.assertEqual(mutation_semantics(a),mutation_semantics(b))
        self.assertTrue(parity_report(d,m)["parity"])
        prior=m.read_bytes()
        with self.assertRaises(ValueError):
            compile_managed_state(SOURCE,compact,m,source_sha=self.digest)
        self.assertEqual(m.read_bytes(),prior)

    def test_reject_changed_source_hash_or_projection_hash(self):
        for attr in ("sourceModelSha256","sourceProjectionSha256"):
            doc=etree.fromstring(self.managed);doc.set(attr,"f"*64)
            with self.subTest(anchor=attr),self.assertRaises(ManagedStateBlocked):
                self.restore(encode(doc))
        with self.assertRaises(ManagedStateBlocked):
            restore_projected_final_state(SOURCE,self.managed,source_sha="a"*64)

    def test_forbid_missing_sections_extra_ops_and_immutable_context(self):
        for mode in ("missing_relations","duplicate","extra_levels","operation","unexpected_attr",
                     "nested","dangling","bad_text"):
            doc=etree.fromstring(self.managed)
            if mode=="missing_relations":doc.remove(doc[1])
            elif mode=="duplicate":doc.append(etree.Element(Q+"Elements"))
            elif mode=="extra_levels":doc.insert(0,etree.Element(Q+"Levels"))
            elif mode=="operation":etree.SubElement(doc[0],Q+"Delete",{"id":"fake"})
            elif mode=="unexpected_attr":doc[0].set("unapproved","yes")
            elif mode=="nested":etree.SubElement(doc[0][0],Q+"Code")
            elif mode=="dangling":doc.find(".//"+Q+"Wall").set("level","absent")
            else:doc[0].text="unapproved"
            dest=self.folder/(mode+".ifc")
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                compile_managed_state(SOURCE,encode(doc),dest,source_sha=self.digest)
            self.assertFalse(dest.exists())

    def test_full_level_edits_never_silently_discarded(self):
        doc=etree.fromstring(self.full)
        doc[0][0].set("elevation","9")
        with self.assertRaises(ManagedStateBlocked):
            compact_from_projected_final_state(SOURCE,encode(doc),source_sha=self.digest)

    def test_bad_xml_and_oversized_payload_fail_without_result(self):
        for bad in (b"<!DOCTYPE a [<!ENTITY e SYSTEM 'file:///x'>]><a>&e;</a>",
                    b"x"*32769):
            with self.subTest(length=len(bad)),self.assertRaises(ValueError):
                self.restore(bad)


class OriginalThreeCaseManagedEquivalenceTests(unittest.TestCase):
    def test_real_prior_exposed_create_update_delete_controls(self):
        # The old developer controls, scorer, and input files are unchanged.
        # Capture accepted full XML at the existing trusted compiler boundary,
        # then actually compile the distinct compact representation in a
        # separate result file and grade it using the existing surrogate.
        original_compile=TrustedCompilationController.compile_accepted
        records={}
        def compare(session,source,destination):
            full=original_compile(session,source,destination)
            view=session.agent_visible_context()
            source_sha=sha256(source.read_bytes()).hexdigest()
            final=session.accepted_xml()
            compact=compact_from_projected_final_state(source,final,source_sha=source_sha)
            restored=restore_projected_final_state(source,compact,source_sha=source_sha)
            self.assertEqual(semantic_digest(restored),semantic_digest(final))
            managed_destination=destination.with_name("managed-native.ifc")
            managed=compile_managed_state(source,compact,managed_destination,source_sha=source_sha)
            self.assertTrue(full.write_committed and managed.write_committed)
            self.assertEqual(mutation_semantics(full),mutation_semantics(managed))
            self.assertTrue(parity_report(destination,managed_destination)["parity"])
            grade=score_source_relative(view.task_id,source,managed_destination,view.instruction)
            self.assertTrue(grade["source_relative_native_checks_pass"])
            self.assertEqual(grade["metric_origin"],"surrogate")
            self.assertIsNone(grade["official_bim_edit_score"])
            self.assertEqual(sha256(source.read_bytes()).hexdigest(),source_sha)
            self.assertNotIn(view.task_id,records)
            records[view.task_id]={
                "full_projected_xml_bytes":len(final),
                "compact_managed_xml_bytes":len(compact),
                "native_operations":[x.operation for x in managed.operations],
                "source_relative_native_pass":True,
            }
            return full

        with patch.object(TrustedCompilationController,"compile_accepted",staticmethod(compare)):
            proof=run_first_pilot_preflight()
        self.assertEqual(set(records),{
            "WIN-UPD-DIR-A-002","WAL-CRE-SPA-A-003","DOR-DEL-DIR-A-001"
        })
        self.assertEqual(proof["offline_native_outputs_scored_by_surrogate"],6)
        self.assertEqual(proof["official_bim_edit_scores_computed"],0)
        for case,result in sorted(records.items()):
            print("ACTUAL_MANAGED_NATIVE",case,result,flush=True)


if __name__=="__main__":
    unittest.main()
