"""Offline transport replay of independently authored existing controls.

Diff generation is developer-side calibration, never an agent tool or a
provided reference solution. No provider or model-generated Python execution.
"""
from difflib import SequenceMatcher
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src.runner.one_shot_text_transport import (
    OneShotTextSession,TextSubmissionBlocked,apply_text_submission,digest,
    MAX_SUBMISSION_BYTES,_lines,
)
from src.direct_markup.document_edit_candidate import (
    OfflineDeclarativeDocument,editable_document,canonical_document,
)
from src.imperative_control.tool_policy import preflight_generated_python
from src.runtime import standalone_object_graph as o,managed_projected_state as m
from src.runtime.ifc_snapshot import snapshot_source
from tests.test_compiler import SOURCE
from tests import test_object_graph_crud_controls as crud
from tests import test_standalone_object_graph as prior


def envelope(filename,base,edits):
    return json.dumps({"filename":filename,"base_sha256":digest(base),"edits":edits},
                      ensure_ascii=False,separators=(",",":")).encode("utf8")


def developer_diff(filename,base,final):
    a,b=_lines(base),_lines(final)
    edits=[{"start":i,"end":j,"text":"".join(b[k:l])}
           for tag,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes()
           if tag!="equal"]
    return envelope(filename,base,edits),len(edits)


class TextTransportTests(unittest.TestCase):
    def test_literal_multi_range_and_unicode(self):
        base="a\n한글\nc\nd\n".encode("utf8")
        raw=envelope("building.xml",base,[
            {"start":0,"end":1,"text":"A\n"},
            {"start":2,"end":3,"text":""},
            {"start":4,"end":4,"text":"끝\n"}])
        s=OneShotTextSession("D_FULL",base,lambda b:None)
        result=s.submit(raw)
        self.assertEqual(result.final_bytes,"A\n한글\nd\n끝\n".encode("utf8"))
        self.assertEqual(result.submission_bytes,len(raw))
        self.assertEqual(result.receipt()["actual_input_tokens"],None)
        self.assertFalse(result.receipt()["model_launch_allowed"])
        with self.assertRaises(TextSubmissionBlocked):s.submit(raw)

    def test_same_serialized_cap_for_all_three_arms(self):
        for arm in ("D_FULL","D_MANAGED","I_NATIVE"):
            base=b"" if arm=="I_NATIVE" else b"old\n"
            filename="solution.py" if arm=="I_NATIVE" else "building.xml"
            initial=envelope(filename,base,[{"start":0,"end":len(_lines(base)),"text":""}])
            raw=envelope(filename,base,[{"start":0,"end":len(_lines(base)),
                        "text":"x"*(MAX_SUBMISSION_BYTES-len(initial))}])
            self.assertEqual(len(raw),MAX_SUBMISSION_BYTES)
            self.assertTrue(apply_text_submission(arm,base,raw))
            with self.assertRaises(TextSubmissionBlocked):
                apply_text_submission(arm,base,raw+b" ")
        base=b"old\n"
        raw=envelope("building.xml",base,[{"start":0,"end":1,"text":"한"*11000}])
        self.assertGreater(len(raw),MAX_SUBMISSION_BYTES)
        with self.assertRaises(TextSubmissionBlocked):
            apply_text_submission("D_FULL",base,raw)

    def test_rejection_consumes_attempt_and_fail_closed(self):
        base=b"a\nb\nc\n"
        edits=[{"start":1,"end":2,"text":"z\n"}]
        valid=envelope("building.xml",base,edits)
        bad=[
            envelope("../building.xml",base,edits),
            envelope("building.xml",b"different\n",edits),
            envelope("building.xml",base,[{"start":0,"end":2,"text":"x\n"},{"start":1,"end":3,"text":"y\n"}]),
            envelope("building.xml",base,[{"start":2,"end":2,"text":"x\n"},{"start":2,"end":2,"text":"y\n"}]),
            envelope("building.xml",base,[{"start":True,"end":2,"text":"x\n"}]),
            envelope("building.xml",base,[{"start":-1,"end":0,"text":"x\n"}]),
            envelope("building.xml",base,[{"start":0,"end":4,"text":"x\n"}]),
            envelope("building.xml",base,[{"start":1,"end":2,"text":"b\n"}]),
            envelope("building.xml",base,[{"start":1,"end":2,"text":"\x00"}]),
            valid.replace(b'"start":1',b'"start":0,"start":1'),
            valid.replace(b'"start":1',b'"start":NaN'),
            valid.replace(b'"start":1',b'"start":1,"BIM_command":"Move"'),
            valid.replace(b'"z\\n"',b'"\\ud800"'),
            b"["*2000+b"]"*2000,
        ]
        for i,raw in enumerate(bad):
            with self.subTest(i=i):
                s=OneShotTextSession("D_FULL",base,lambda b:None)
                with self.assertRaises(TextSubmissionBlocked):s.submit(raw)
                with self.assertRaises(TextSubmissionBlocked):s.submit(valid)
        s=OneShotTextSession("D_FULL",base,lambda b:(_ for _ in ()).throw(ValueError("reject")))
        with self.assertRaises(ValueError):s.submit(valid)
        with self.assertRaises(TextSubmissionBlocked):s.submit(valid)

    def test_native_envelope_same_budget_preflight_only(self):
        code="import ifcopenshell\nm=ifcopenshell.open('input.ifc')\nm.by_type('IfcWall')[0].Name='Calibration'\nm.write('result.ifc')\n"
        raw=envelope("solution.py",b"",[{"start":0,"end":0,"text":code}])
        s=OneShotTextSession("I_NATIVE",b"",preflight_generated_python)
        result=s.submit(raw)
        self.assertEqual(result.final_bytes,code.encode())
        self.assertFalse(result.receipt()["native_execution_authorized"])
        self.assertFalse(preflight_generated_python(result.final_bytes).execution_authorized)
        print("NATIVE_SYNTAX_ONLY_ENVELOPE",len(raw),flush=True)

    def test_full_document_edit_and_invalid_final(self):
        sha=snapshot_source(SOURCE).source_sha256
        for arm in ("D_FULL","D_MANAGED"):
            with self.subTest(arm=arm),TemporaryDirectory() as t:
                session=OfflineDeclarativeDocument(arm,SOURCE,source_sha=sha)
                self.assertEqual(set(session.observation()),
                     {"filename","text","base_sha256","line_index_base"})
                lines=_lines(session.base)
                field='extrusionDepth="3.0"' if arm=="D_FULL" else 'height="3.0"'
                if arm=="D_MANAGED" and not any(field in x for x in lines):
                    field='height="3"'
                index=next(i for i,x in enumerate(lines) if "<Wall " in x and field in x)
                new=lines[index].replace(field,field.split("=")[0]+'="3.3"')
                raw=envelope("building.xml",session.base,[{"start":index,"end":index+1,"text":new}])
                accepted=session.submit(raw)
                self.assertLess(accepted.submission_bytes,MAX_SUBMISSION_BYTES)
                path=Path(t)/"result.ifc"
                session.compile_accepted(path)
                self.assertTrue(path.is_file())
                with self.assertRaises(TextSubmissionBlocked):
                    session.compile_accepted(Path(t)/"second.ifc")
                # A non-XML edit must never produce a native output.
                bad=OfflineDeclarativeDocument(arm,SOURCE,source_sha=sha)
                raw=envelope("building.xml",bad.base,[{"start":index,"end":index+1,"text":"<Move/>\n"}])
                with self.assertRaises(ValueError):bad.submit(raw)
                with self.assertRaises(TextSubmissionBlocked):
                    bad.compile_accepted(Path(t)/"bad.ifc")
                self.assertFalse((Path(t)/"bad.ifc").exists())

    def test_deadline_and_exclusive_output_commit(self):
        sha=snapshot_source(SOURCE).source_sha256
        def session_and_payload():
            s=OfflineDeclarativeDocument("D_FULL",SOURCE,source_sha=sha)
            lines=_lines(s.base)
            index=next(i for i,x in enumerate(lines) if "<Wall " in x and 'extrusionDepth="3.0"' in x)
            raw=envelope("building.xml",s.base,[{"start":index,"end":index+1,
                         "text":lines[index].replace('extrusionDepth="3.0"','extrusionDepth="3.3"')}])
            return s,raw
        with TemporaryDirectory() as t:
            s,raw=session_and_payload()
            s._session._started-=181
            with self.assertRaises(TextSubmissionBlocked):s.submit(raw)
            s,raw=session_and_payload();s.submit(raw)
            out=Path(t)/"result.ifc"
            actual=o.compile_object_graph
            def late(raw,staged):
                report=actual(raw,staged)
                s._session._started-=181
                return report
            with patch.object(o,"compile_object_graph",late):
                with self.assertRaisesRegex(TextSubmissionBlocked,"Deadline"):
                    s.compile_accepted(out)
            self.assertFalse(out.exists())
            self.assertEqual(list(Path(t).iterdir()),[])
            s,raw=session_and_payload();s.submit(raw)
            out.write_bytes(b"untouched")
            with self.assertRaises(TextSubmissionBlocked):s.compile_accepted(out)
            self.assertEqual(out.read_bytes(),b"untouched")

    def test_public_controls_transport_replay(self):
        full_compile=o.compile_object_graph_source_delta
        managed_compile=m.compile_managed_state
        receipts=[]
        names={"object-native.ifc","full-delete.ifc","full-wall.ifc",
               "managed-native.ifc","managed-delete.ifc","managed-wall.ifc"}
        # Intercept the developer-authored final documents BEFORE compilation;
        # replay their literal text edits and feed the accepted full state to
        # the original runtime. Native reference + scoring remain unchanged.
        def replay(arm,source,sha,final,dest):
            session=OfflineDeclarativeDocument(arm,source,source_sha=sha,
                                               allow_inherited_findings=arm=="D_FULL")
            final_view=editable_document(arm,final)
            raw,n=developer_diff("building.xml",session.base,final_view)
            accepted=session.submit(raw)
            self.assertEqual(accepted.final_bytes,final_view)
            self.assertEqual(canonical_document(arm,accepted.final_bytes),
                             canonical_document(arm,final))
            receipt=accepted.receipt()
            receipts.append((arm,dest.name,receipt["initial_document_bytes"],
                            receipt["final_document_bytes"],receipt["submission_bytes"],n))
            # Avoid recursively invoking the interception wrapper.
            with patch.object(o,"compile_object_graph_source_delta",full_compile), \
                 patch.object(m,"compile_managed_state",managed_compile):
                return session.compile_accepted(dest)
        def full(raw,dest,*,trusted_source,source_sha256):
            if dest.name not in names:
                return full_compile(raw,dest,trusted_source=trusted_source,source_sha256=source_sha256)
            return replay("D_FULL",trusted_source,source_sha256,raw,dest)
        def managed(source,raw,dest,*,source_sha):
            if dest.name not in names:
                return managed_compile(source,raw,dest,source_sha=source_sha)
            return replay("D_MANAGED",source,source_sha,raw,dest)
        with patch.object(o,"compile_object_graph_source_delta",full), \
             patch.object(crud,"compile_managed_state",managed), \
             patch.object(prior,"compile_managed_state",managed):
            for cls,method in (
                (prior.ObjectGraphTests,"test_actual_public_window_move_three_controls"),
                (crud.ObjectGraphCRUDControls,"test_original_door_mapped_geometry_delete_three_representations"),
                (crud.ObjectGraphCRUDControls,"test_original_wall_create_two_joins_three_representations"),
            ):
                outcome=unittest.TestResult()
                cls(method).run(outcome)
                self.assertTrue(outcome.wasSuccessful(),(outcome.errors,outcome.failures))
        self.assertEqual(len(receipts),6)
        for row in receipts:
            self.assertLessEqual(row[4],MAX_SUBMISSION_BYTES)
            if row[0]=="D_FULL":self.assertGreater(row[3],MAX_SUBMISSION_BYTES)
            print("PUBLIC_TEXT_REPLAY",*row,flush=True)


if __name__=="__main__":
    unittest.main()
