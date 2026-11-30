"""Host-only prospective document editing adapter for offline calibration.

Only the literal file text and its hash are exposed. The source path, native
compiler and independent evaluator remain on the trusted side. This is not a
live provider, sandbox, or approval of the frozen three-arm candidate.
"""
from __future__ import annotations

from dataclasses import replace
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from lxml import etree

from src.runner.one_shot_text_transport import (
    FILES,MAX_DOCUMENT_BYTES,OneShotTextSession,TextSubmissionBlocked,digest,need,
)
from src.runtime import standalone_ifc_graph as graph
from src.runtime import standalone_object_graph as obj
from src.runtime import managed_projected_state as managed
from src.runtime.ifc_snapshot import snapshot_source
from src.security.agent_boundary import check_xml_bytes


def canonical_document(arm,raw):
    """Only remove layout whitespace in the two known leaf-record grammars.

    Never strip attribute values or accept comments, nested content, DTDs or
    unexpected sections. Actual grammar validation is delegated to runtime.
    """
    need(arm in ("D_FULL","D_MANAGED"),"Only declarative documents")
    check_xml_bytes(raw)
    need(len(raw)<=MAX_DOCUMENT_BYTES,"Document exceeds transport ceiling")
    try:
        raw.decode("utf8","strict")
        root=etree.fromstring(raw,parser=etree.XMLParser(
            resolve_entities=False,load_dtd=False,no_network=True,
            huge_tree=False,recover=False))
    except (UnicodeError,etree.XMLSyntaxError) as exc:
        raise TextSubmissionBlocked("Invalid document XML") from exc
    info=root.getroottree().docinfo
    need(not info.doctype and info.encoding.upper().replace("-","")=="UTF8"
         and root.getprevious() is None and root.getnext() is None,
         "Unexpected XML header or external nodes")
    q=graph.Q if arm=="D_FULL" else managed.Q
    name="IfcGraph" if arm=="D_FULL" else "ManagedState"
    sections=("Objects","Resources") if arm=="D_FULL" else ("Elements","Relations")
    need(root.tag==q+name and [c.tag for c in root]==[q+x for x in sections],
         "Incomplete or foreign document")
    for n in root.iter():
        need(isinstance(n.tag,str) and n.tag.startswith(q)
             and not (n.text or "").strip() and not (n.tail or "").strip(),
             "Only declarative leaf records and layout whitespace")
        n.text=None
        n.tail=None
    for section in root:
        need(not section.attrib and all(len(n)==0 for n in section),
             "Unexpected section attributes or nested records")
    result=etree.tostring(root,encoding="utf-8",xml_declaration=True)
    need(len(result)<=MAX_DOCUMENT_BYTES,"Canonical document exceeds ceiling")
    return result


def editable_document(arm,raw):
    root=etree.fromstring(canonical_document(arm,raw))
    return etree.tostring(root,encoding="utf-8",xml_declaration=True,pretty_print=True)


class OfflineDeclarativeDocument:
    """One attempt, source-bound full-state compilation, no live model access."""
    def __init__(self,arm,source:Path,*,source_sha,allow_inherited_findings=False):
        need(arm in ("D_FULL","D_MANAGED"),"Unsupported declarative arm")
        self.arm=arm
        self._source=Path(source)
        self._source_sha=source_sha
        self._audit=allow_inherited_findings
        self._check_source()
        raw=(obj.export_object_source(self._source) if arm=="D_FULL" else
             managed.project_managed_state(self._source,source_sha=source_sha))
        self._check_source()
        self.base=editable_document(arm,raw)
        self._root=dict(etree.fromstring(raw).attrib)
        self._session=OneShotTextSession(arm,self.base,self._validate)
        self._accepted=None
        self._compile_attempted=False

    def _check_source(self):
        need(self._source.is_file() and not self._source.is_symlink()
             and snapshot_source(self._source).source_sha256==self._source_sha,
             "Trusted source changed")

    def observation(self):
        # Full actual document, no task-specific selected records or answer hints.
        return {"filename":FILES[self.arm],"text":self.base.decode("utf8"),
                "base_sha256":digest(self.base),"line_index_base":0}

    def _validate(self,raw):
        self._check_source()
        canonical=canonical_document(self.arm,raw)
        need(dict(etree.fromstring(canonical).attrib)==self._root,
             "Document root schema/anchors are immutable")
        if self.arm=="D_FULL":
            obj.expand_object_graph(canonical)
        else:
            managed.restore_projected_final_state(
                self._source,canonical,source_sha=self._source_sha)
        need(canonical!=canonical_document(self.arm,self.base),
             "Whitespace-only document edit")

    def submit(self,raw):
        self._accepted=self._session.submit(raw)
        return self._accepted

    def compile_accepted(self,destination:Path):
        need(self._accepted is not None and not self._compile_attempted,
             "No accepted text or compile attempt already consumed")
        self._compile_attempted=True
        self._session.check_deadline()
        self._check_source()
        destination=Path(destination)
        need(destination.resolve()!=self._source.resolve(),"Source/result alias")
        need(not destination.exists() and not destination.is_symlink(),
             "Result path exists")
        raw=canonical_document(self.arm,self._accepted.final_bytes)
        destination.parent.mkdir(parents=True,exist_ok=True)
        # The compiler has its own atomic native gate. Use a private fresh
        # output first so a late result or source mutation cannot be published.
        # This is a deadline admission check, not an interruptible worker.
        with TemporaryDirectory(prefix=".document-edit-",dir=destination.parent) as tmp:
            staged=Path(tmp)/destination.name
            if self.arm=="D_MANAGED":
                result=managed.compile_managed_state(
                    self._source,raw,staged,source_sha=self._source_sha)
            elif self._audit:
                result=obj.compile_object_graph_source_delta(
                    raw,staged,trusted_source=self._source,source_sha256=self._source_sha)
            else:
                result=obj.compile_object_graph(raw,staged)
            self._check_source()
            self._session.check_deadline()
            if self.arm=="D_MANAGED":
                result=replace(result,output_file=destination)
            try:
                os.link(staged,destination,follow_symlinks=False)
            except FileExistsError as exc:
                raise TextSubmissionBlocked("Result path appeared; no overwrite") from exc
        return result
