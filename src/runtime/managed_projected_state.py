"""Bounded v0.1 managed-state submission variant for offline BIM-Edit controls.

The full projected Building and compact ManagedState are declarative final
documents, never operation lists. Both still depend on the original IFC.
Only immutable root/Levels context is reconstructed by the trusted host.
This does NOT implement a self-contained/native-complete D_FULL or expand
the compiler's supported IFC mutation set.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from lxml import etree

from src.runtime.ifc_projection import project_ifc
from src.runtime.markup_normal_form import NS, semantic_digest
from src.runtime.xml_parser import parse_xml
from src.security.agent_boundary import check_xml_bytes

Q="{"+NS+"}"
MAX_MANAGED_BYTES=32768
VERSION="0.1-managed-candidate"


class ManagedStateBlocked(ValueError):
    pass


def _need(condition,why):
    if not condition:
        raise ManagedStateBlocked(why)


def _tree(raw:bytes):
    check_xml_bytes(raw)
    return etree.fromstring(raw,parser=etree.XMLParser(
        resolve_entities=False,load_dtd=False,no_network=True,
        huge_tree=False,recover=False,
    ))


def _serialize(tree):
    return etree.tostring(tree,encoding="utf-8",xml_declaration=True,
                          pretty_print=False)


def _baseline(source:Path,source_sha:str):
    source=Path(source)
    _need(source.is_file() and not source.is_symlink(),
          "Require original regular source IFC")
    p=project_ifc(source)
    _need(p.source.source_sha256==source_sha,
          "Original IFC SHA differs from the managed-state contract")
    parse_xml(p.xml,expected_source_sha256=source_sha)
    root=_tree(p.xml)
    _need([e.tag for e in root]==[Q+"Levels",Q+"Elements",Q+"Relations"],
          "Unexpected original projected state sections")
    return root,p.xml


def _anchors(source_sha,source_xml):
    return {"version":VERSION,"sourceModelSha256":source_sha,
            "sourceProjectionSha256":sha256(source_xml).hexdigest()}


def _compact(original,source_xml,final,source_sha):
    _need(final.tag==original.tag and dict(final.attrib)==dict(original.attrib),
          "Full projected root metadata is immutable")
    _need([e.tag for e in final]==[Q+"Levels",Q+"Elements",Q+"Relations"],
          "Every projected state section is required for this variant")
    level_signature=lambda x: sorted(tuple(sorted(n.attrib.items())) for n in x[0])
    _need(level_signature(original)==level_signature(final),
          "Level changes are outside the managed-state variant")
    root=etree.Element(Q+"ManagedState",nsmap={None:NS},
                       attrib=_anchors(source_sha,source_xml))
    for section in final[1:]:
        node=deepcopy(section)
        # Preserve semantic state; pretty-print whitespace is not data.
        node.tail=None
        if not (node.text or "").strip():
            node.text=None
        for child in node:
            if not (child.tail or "").strip():
                child.tail=None
        root.append(node)
    raw=_serialize(root)
    _need(len(raw)<=MAX_MANAGED_BYTES,"Managed final submission exceeds byte ceiling")
    return raw


def project_managed_state(source:Path,*,source_sha:str)->bytes:
    """Trusted source-only starting document; all managed elements/relations."""
    root,raw=_baseline(source,source_sha)
    return _compact(root,raw,root,source_sha)


def compact_from_projected_final_state(
    source:Path,full_final_xml:bytes,*,source_sha:str,
)->bytes:
    """Developer-only equivalence control, not a model-side editing helper."""
    original,raw=_baseline(source,source_sha)
    parse_xml(full_final_xml,expected_source_sha256=source_sha)
    final=_tree(full_final_xml)
    compact=_compact(original,raw,final,source_sha)
    restored=_restore(original,raw,compact,source_sha)
    _need(semantic_digest(restored)==semantic_digest(full_final_xml),
          "Compaction changed projected document semantics")
    return compact


def _restore(original,source_xml,managed_xml,source_sha):
    _need(type(managed_xml) is bytes and 0<len(managed_xml)<=MAX_MANAGED_BYTES,
          "Managed state must be bounded UTF-8 bytes")
    # Match the actual one-shot byte ceiling; no decompression/hidden payload.
    managed_xml.decode("utf-8",errors="strict")
    root=_tree(managed_xml)
    _need(root.tag==Q+"ManagedState"
          and dict(root.attrib)==_anchors(source_sha,source_xml)
          and [e.tag for e in root]==[Q+"Elements",Q+"Relations"]
          and not (root.text or "").strip()
          and not (root.tail or "").strip(),
          "Wrong source anchors or incomplete/extended managed state")
    for section in root:
        _need(not section.attrib and not (section.text or "").strip()
              and not (section.tail or "").strip(),
              "Unapproved managed section content")
        for e in section:
            _need(isinstance(e.tag,str) and len(e)==0
                  and not (e.text or "").strip()
                  and not (e.tail or "").strip(),
                  "Managed state must contain declarative leaf records only")
    result=deepcopy(original)
    for index,section in enumerate(root,start=1):
        result.replace(result[index],deepcopy(section))
    xml=_serialize(result)
    # Existing typed parser/XSD and then compiler binder verify all nodes,
    # stable IDs, actual geometry, relation closure and source preservation.
    parse_xml(xml,expected_source_sha256=source_sha)
    return xml


def restore_projected_final_state(source:Path,managed_xml:bytes,*,source_sha:str)->bytes:
    """Reconstitute immutable source context outside the authoring loop."""
    original,raw=_baseline(source,source_sha)
    return _restore(original,raw,managed_xml,source_sha)


def compile_managed_state(source:Path,managed_xml:bytes,destination:Path,*,source_sha:str):
    """Trusted compiler; new IFC, same native compiler, same output checks."""
    from src.runtime.compiler import compile_declarative_xml
    xml=restore_projected_final_state(source,managed_xml,source_sha=source_sha)
    return compile_declarative_xml(source,xml,destination)
