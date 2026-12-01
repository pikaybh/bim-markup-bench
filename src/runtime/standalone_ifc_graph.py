"""Experimental self-contained IFC entity-graph XML, offline calibration only.

Unlike the v0.1 managed projection this has no IFC backing file at import.
All forward explicit attributes are represented as typed declarative state.
This is deliberately a low-level IFC graph, not a usable high-level BIXML
language or a claim of complete support for all IFC schemas/constructs.
No model/provider invocation. No external files, raw STEP or command lists.
"""
from __future__ import annotations
from collections import Counter
from hashlib import sha256
import json
import math
import re
from pathlib import Path

import ifcopenshell
import ifcopenshell.validate
from lxml import etree

from src.runtime.transaction import stage_and_commit

NS="urn:bim-markup-bench:experimental:standalone-ifc-graph:v1"
Q="{"+NS+"}"
SCHEMAS={"IFC4","IFC4X3","IFC4X3_ADD2"}
LEGACY_NULL_FIELDS={("IfcCurveBoundedPlane","InnerBoundaries"),
                    ("IfcRelSpaceBoundary","RelatedBuildingElement")}


def _legacy_null_field(schema,cls,field):
    return schema=="IFC4X3" and (cls,field) in LEGACY_NULL_FIELDS
MAX_BYTES=2_000_000
MAX_ENTITIES=10000
MAX_NODES=100000
MAX_DEPTH=24
MAX_ID=10000000
MAX_TEXT=16384

class StandaloneGraphError(ValueError):
    pass

def need(condition,why):
    if not condition:
        raise StandaloneGraphError(why)

def _node(parent,tag,**attrs):
    return etree.SubElement(parent,Q+tag,attrib=attrs)

def _value(parent,value,depth=0):
    need(depth<=MAX_DEPTH,"Value nesting exceeds limit")
    if value is None:
        _node(parent,"Null")
    elif isinstance(value,ifcopenshell.entity_instance):
        if value.id():
            _node(parent,"Ref",id=str(value.id()))
        else:
            n=_node(parent,"Typed",type=value.is_a())
            need(len(value)==1,"Unsupported inline IFC type")
            _value(n,value[0],depth+1)
    elif type(value) is tuple:
        n=_node(parent,"Aggregate")
        for item in value:
            _value(n,item,depth+1)
    elif type(value) is bool:
        _node(parent,"Boolean").text="true" if value else "false"
    elif type(value) is int:
        need(abs(value)<=2**63-1,"Integer outside supported bounds")
        _node(parent,"Integer").text=str(value)
    elif type(value) is float:
        need(math.isfinite(value),"Nonfinite number")
        _node(parent,"Real").text=repr(value)
    elif type(value) is str:
        need(len(value)<=MAX_TEXT,"Text too large")
        _node(parent,"Text").text=value
    else:
        raise StandaloneGraphError("Unsupported IFC attribute type")

def export_model(model)->bytes:
    """Serialize every explicit IFC entity record, not an editable subset."""
    schema=model.schema_identifier
    need(schema in SCHEMAS,"Unsupported native schema version")
    root=etree.Element(Q+"IfcGraph",nsmap={None:NS},attrib={"version":"1","schema":schema})
    entities=sorted(model,key=lambda e:e.id())
    need(0<len(entities)<=MAX_ENTITIES,"Entity count exceeds prototype budget")
    for entity in entities:
        need(0<entity.id()<=MAX_ID,"Invalid entity identity")
        n=_node(root,"Entity",id=str(entity.id()),type=entity.is_a())
        for i,value in enumerate(entity):
            attr=_node(n,"Attribute",name=entity.attribute_name(i))
            if entity.attribute_type(i)=="DERIVED":
                need(value is None,"Unexpected derived attribute representation")
                _node(attr,"Derived")
            else:
                _value(attr,value)
    raw=etree.tostring(root,encoding="utf-8",xml_declaration=True)
    need(len(raw)<=MAX_BYTES,"Standalone XML exceeds local engineering budget")
    return raw

def export_source(source:Path)->bytes:
    from src.runtime.ifc_snapshot import snapshot_source
    before=snapshot_source(source)
    raw=export_model(ifcopenshell.open(str(source)))
    need(snapshot_source(source).source_sha256==before.source_sha256,"Source changed")
    return raw

def _parse(raw):
    need(type(raw) is bytes and 0<len(raw)<=MAX_BYTES,"Invalid XML byte length")
    try:
        raw.decode("utf-8","strict")
        need(b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(),
             "DTD/entities forbidden")
        tree=etree.fromstring(raw,parser=etree.XMLParser(
            resolve_entities=False,load_dtd=False,no_network=True,
            huge_tree=False,recover=False))
        info=tree.getroottree().docinfo
        need(not info.doctype and info.encoding.upper().replace("-","")=="UTF8",
             "DTD and non-UTF8 encoding forbidden")
        need(tree.getprevious() is None and tree.getnext() is None,
             "Unexpected XML nodes outside document root")
    except (UnicodeError,etree.XMLSyntaxError) as exc:
        raise StandaloneGraphError("Invalid UTF-8 XML") from exc
    stack=[(tree,0)]
    count=0
    while stack:
        n,depth=stack.pop()
        count+=1
        need(count<=MAX_NODES and depth<=MAX_DEPTH,"XML structural quota exceeded")
        need(isinstance(n.tag,str) and n.tag.startswith(Q),"Foreign XML node")
        need(not (n.tail or "").strip(),"Unexpected mixed content")
        need(len(n.text or "")<=MAX_TEXT,"Text exceeds quota")
        stack.extend((child,depth+1) for child in n)
    return tree

def _shape(node,tag,attrs,*,children=None,text=False):
    need(node.tag==Q+tag and set(node.attrib)==set(attrs),"Invalid graph grammar")
    if children is not None:
        need(len(node)==children,"Invalid graph arity")
    if not text:
        need(not (node.text or "").strip(),"Unexpected graph text")

def _id(raw):
    need(isinstance(raw,str) and re.fullmatch(r"[1-9][0-9]{0,7}",raw) is not None,
         "Invalid entity ID")
    value=int(raw)
    need(value<=MAX_ID,"Entity ID exceeds limit")
    return value

def _decode(n,model,entities,schema):
    tag=n.tag[len(Q):]
    if tag=="Null":
        _shape(n,tag,(),children=0)
        return None
    if tag=="Ref":
        _shape(n,tag,("id",),children=0)
        idx=_id(n.get("id"))
        need(idx in entities,"Dangling IFC reference")
        return entities[idx]
    if tag=="Aggregate":
        _shape(n,tag,())
        return tuple(_decode(c,model,entities,schema) for c in n)
    if tag=="Typed":
        _shape(n,tag,("type",),children=1)
        name=n.get("type")
        try:
            decl=schema.declaration_by_name(name)
        except Exception as exc:
            raise StandaloneGraphError("Unknown inline IFC type") from exc
        need(decl.as_type_declaration() is not None and decl.name()==name,
             "Only exact schema-defined inline value types permitted")
        return model.create_entity(name,_decode(n[0],model,entities,schema))
    need(tag in {"Boolean","Integer","Real","Text"},"Unsupported graph value node")
    _shape(n,tag,(),children=0,text=True)
    s=n.text or ""
    if tag=="Text":
        return s
    if tag=="Boolean":
        need(s in ("true","false"),"Invalid boolean")
        return s=="true"
    if tag=="Integer":
        need(re.fullmatch(r"-?(0|[1-9][0-9]{0,18})",s) is not None,"Invalid integer")
        value=int(s)
        need(abs(value)<=2**63-1,"Integer outside supported bounds")
        return value
    need(len(s)<=64 and re.fullmatch(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?",s) is not None,
         "Invalid real")
    value=float(s)
    need(math.isfinite(value),"Nonfinite real")
    return value

def _reconstruct_graph(raw:bytes,validate_native,*,audit_legacy_nulls=False):
    """Private reconstruction; all public entry points enforce a native gate."""
    root=_parse(raw)
    _shape(root,"IfcGraph",("version","schema"))
    name=root.get("schema")
    need(root.get("version")=="1" and name in SCHEMAS,"Unsupported graph version/schema")
    need(0<len(root)<=MAX_ENTITIES,"Entity count exceeds limit")
    schema=ifcopenshell.ifcopenshell_wrapper.schema_by_name(name)
    # The ordinary IFC4X3 constructor aliases ADD2. Preserve the exact
    # older schema using the documented explicit version constructor.
    model=(ifcopenshell.file(schema_version=(4,3,0,0)) if name=="IFC4X3"
           else ifcopenshell.file(schema=name))
    need(model.schema_identifier==name,"IFC engine selected a different schema")
    entities={}
    declarations={}
    try:
        for n in root:
            _shape(n,"Entity",("id","type"))
            idx=_id(n.get("id"))
            need(idx not in entities,"Duplicate entity ID")
            decl=schema.declaration_by_name(n.get("type")).as_entity()
            need(decl is not None and decl.name()==n.get("type") and not decl.is_abstract(),
                 "Invalid concrete IFC class")
            need(len(n)==len(decl.all_attributes()),"Missing or extra explicit attribute")
            entities[idx]=model.create_entity(decl.name(),id=idx)
            declarations[idx]=decl
        for n in root:
            idx=_id(n.get("id"))
            e=entities[idx]
            decl=declarations[idx]
            for i,(a,definition,derived) in enumerate(zip(n,decl.all_attributes(),decl.derived())):
                _shape(a,"Attribute",("name",),children=1)
                need(a.get("name")==definition.name(),"Attribute identity/order mismatch")
                if derived:
                    _shape(a[0],"Derived",(),children=0)
                    continue
                value=_decode(a[0],model,entities,schema)
                need(value is not None or definition.optional() or
                     (audit_legacy_nulls and _legacy_null_field(name,e.is_a(),definition.name())),
                     "Required attribute absent")
                if value is not None:
                    e[i]=value
        guids=[e.GlobalId for e in model.by_type("IfcRoot")]
        need(len(guids)==len(set(guids)),"Duplicate IFC GlobalId")
        validate_native(model)
    except StandaloneGraphError:
        raise
    except Exception as exc:
        raise StandaloneGraphError("IFC reconstruction rejected invalid typed graph") from exc
    # Detect native coercion, omitted data or type changes by comparing the
    # canonical state after reconstruction, rather than accepting silent loss.
    normalized=export_model(model)
    # Ignore document indentation and entity record ordering only.
    def state(tree):
        records=[]
        for child in sorted(tree,key=lambda n:_id(n.get("id"))):
            for n in child.iter():
                if n.tag!=Q+"Text" and not (n.text or "").strip():
                    n.text=None
                n.tail=None
            records.append(etree.tostring(child,method="c14n"))
        return records
    need(state(root)==state(_parse(normalized)),"Native state differs from requested XML")
    return model

def _strict_native(model):
    logger=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,logger,express_rules=False)
    need(not logger.statements,"Native IFC schema validation rejected graph")


def import_graph(raw:bytes):
    """Strict public importer; no source-defect allowance."""
    return _reconstruct_graph(raw,_strict_native)


def _legacy_boundary_key(model,item):
    """Only two observed IFC4X3 required-null defects with exact context.

    Bind the whole forward closure of the affected boundary, and the incoming
    usage of the defective node, geometry wrapper and boundary. No broad
    required-null waiver; edits inside these closures may be conservatively
    refused even if legitimate. This is not a full model scope oracle.
    """
    entity=item.get("instance")
    attribute=item.get("attribute")
    need(model.schema_identifier=="IFC4X3" and
         item.get("level")=="error" and item.get("type")=="schema" and
         item.get("message")=="Attribute not optional" and
         isinstance(entity,ifcopenshell.entity_instance) and entity.id()>0,
         "Unapproved native schema finding")
    anchors=[entity]
    if attribute=="IfcCurveBoundedPlane.InnerBoundaries":
        need(entity.is_a()=="IfcCurveBoundedPlane" and entity.InnerBoundaries is None,
             "Unapproved boundary plane finding")
        parents=list(model.get_inverse(entity))
        need(len(parents)==1 and parents[0].is_a()=="IfcConnectionSurfaceGeometry"
             and parents[0].SurfaceOnRelatingElement==entity,
             "Ambiguous defective boundary geometry")
        anchors.append(parents[0])
        parents=list(model.get_inverse(parents[0]))
        need(len(parents)==1 and parents[0].is_a()=="IfcRelSpaceBoundary"
             and parents[0].ConnectionGeometry==anchors[-1],
             "Ambiguous defective boundary owner")
        boundary=parents[0]
        need(boundary.PhysicalOrVirtualBoundary=="PHYSICAL" and
             boundary.InternalOrExternalBoundary=="INTERNAL",
             "Unapproved physical boundary context")
        anchors.append(boundary)
    elif attribute=="IfcRelSpaceBoundary.RelatedBuildingElement":
        boundary=entity
        need(boundary.is_a()=="IfcRelSpaceBoundary" and
             boundary.RelatedBuildingElement is None and
             boundary.PhysicalOrVirtualBoundary=="VIRTUAL" and
             boundary.InternalOrExternalBoundary=="INTERNAL" and
             boundary.ConnectionGeometry is not None,
             "Unapproved virtual boundary finding")
    else:
        raise StandaloneGraphError("Unapproved native schema finding")
    need(boundary.RelatingSpace is not None and boundary.RelatingSpace.is_a("IfcSpace"),
         "Unapproved relating space")
    def record(e):
        # Do not use str(entity): the native writer rounds binary64 values.
        n=etree.Element(Q+"Entity",id=str(e.id()),type=e.is_a())
        for i,v in enumerate(e):
            a=_node(n,"Attribute",name=e.attribute_name(i))
            if e.attribute_type(i)=="DERIVED":
                _node(a,"Derived")
            else:
                _value(a,v)
        return e.id(),sha256(etree.tostring(n,method="c14n")).hexdigest()
    closure=sorted(record(e) for e in model.traverse(boundary))
    need(len(closure)<=MAX_ENTITIES,"Defect context too large")
    def inbound(e):
        return tuple(sorted(record(p) for p in model.get_inverse(e)))
    return ("legacy-required-null",entity.id(),attribute,
            sha256(repr(closure).encode("utf8")).hexdigest(),
            tuple((e.id(),sha256(repr(inbound(e)).encode("utf8")).hexdigest())
                  for e in anchors))


def _inherited_schema_findings(model):
    """Conservative exceptions for the explicitly supported source defects.

    Bind exact native validator message, affected record, referenced record and
    incoming references. Unknown/unattributable findings always fail closed.
    Do not count merely the number of errors or permit arbitrary old errors.
    The findings are host-private; no IFC record is exposed in the report.
    """
    logger=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,logger,express_rules=False)
    findings=Counter()
    for item in logger.statements:
        if model.schema_identifier=="IFC4X3" and item.get("attribute") in {
                "IfcCurveBoundedPlane.InnerBoundaries",
                "IfcRelSpaceBoundary.RelatedBuildingElement"}:
            findings[_legacy_boundary_key(model,item)]+=1
            continue
        owner=item.get("instance")
        need(item.get("level")=="error" and item.get("type")=="schema"
             and item.get("attribute")=="LastModifyingApplication"
             and isinstance(owner,ifcopenshell.entity_instance)
             and owner.id()>0 and owner.is_a()=="IfcOwnerHistory",
             "Unapproved native schema finding")
        target=owner.LastModifyingApplication
        need(isinstance(target,ifcopenshell.entity_instance)
             and target.id()>0 and not target.is_a("IfcApplication"),
             "Unapproved owner-history finding")
        message=item.get("message")
        need(isinstance(message,str) and bool(message),
             "Unattributable native schema finding")
        # Bind inbound usage of the defective record as well: an existing
        # bad owner history may not be silently assigned to a new object.
        def contains(v):
            if isinstance(v,ifcopenshell.entity_instance):
                return v.id()==owner.id()
            return isinstance(v,tuple) and any(contains(x) for x in v)
        usage=tuple(sorted((e.id(),e.is_a(),e.attribute_name(i))
                           for e in model.get_inverse(owner)
                           for i,v in enumerate(e) if contains(v)))
        key=(owner.id(),target.id(),target.is_a(),
             sha256(message.encode("utf8")).hexdigest(),
             sha256(str(owner).encode("utf8")).hexdigest(),
             sha256(str(target).encode("utf8")).hexdigest(),usage)
        findings[key]+=1
    return findings



# Native STEP serializer uses ~15 significant digits in the installed
# kernel. Preserve binary64 round-trip precision for the legacy schema.
# Match ONLY real tokens in trusted kernel-generated entity records;
# skip strings (including doubled quotes), binary, references and enums.
_STEP_TOKEN=re.compile(r"'(?:[^']|'')*'|" r'"[0-9A-Fa-f]*"|' r"#[0-9]+|"
                       r"\.[A-Z_][A-Z_0-9]*\.|"
                       r"[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[Ee][-+]?[0-9]+)?|"
                       r"[-+]?[0-9]+[Ee][-+]?[0-9]+|[-+]?[0-9]+")
_STEP_REAL=re.compile(r"[-+]?(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[Ee][-+]?[0-9]+)?|"
                      r"[-+]?[0-9]+[Ee][-+]?[0-9]+")


def _write_exact_native(model,path,*,force_exact=False):
    if model.schema_identifier!="IFC4X3" and not force_exact:
        model.write(str(path))
        return
    # No original STEP text or model-supplied STEP is used. Native engine
    # owns the header, record syntax, string escaping, and nonreal values.
    root=_parse(export_model(model))
    values={_id(n.get("id")):[v.text for v in n.iter(Q+"Real")] for n in root}
    seen=set()
    lines=[]
    for line in model.to_string().splitlines(keepends=True):
        match=re.fullmatch(r"(#[0-9]+=\w+\()(.*)(\);)(\r?\n)?",line)
        if not match:
            need(not line.startswith("#"),"Unexpected native STEP record layout")
            lines.append(line)
            continue
        prefix,body,suffix,end=match.groups()
        idx=int(prefix[1:prefix.index("=")])
        need(idx in values and idx not in seen,"Unexpected native STEP entity ID")
        seen.add(idx)
        reals=iter(values[idx])
        def replace_real(m):
            token=m.group()
            if not _STEP_REAL.fullmatch(token):
                return token
            lexical=next(reals,None)
            need(lexical is not None,"Native STEP real count mismatch")
            # STEP exponent syntax still requires a decimal point.
            mantissa,sep,exponent=lexical.upper().partition("E")
            if "." not in mantissa:
                mantissa+="."
            return mantissa+sep+exponent
        body=_STEP_TOKEN.sub(replace_real,body)
        need(next(reals,None) is None,"Native STEP real count mismatch")
        lines.append(prefix+body+suffix+(end or ""))
    need(seen==set(values),"Native STEP entity inventory mismatch")
    Path(path).write_bytes("".join(lines).encode("utf8"))


def compile_standalone_graph_source_delta(
    raw:bytes,destination:Path,*,trusted_source:Path,source_sha256:str,
):
    """Offline calibration variant, not the strict standalone public path.

    Source is used ONLY to independently audit inherited schema defects; it
    does not supply any geometry, attributes or entities to reconstruction.
    A source must be a host-selected SHA-pinned file, never a model argument.
    No general schema-error waiver, original task evaluator, or trial launch.
    """
    from src.runtime.ifc_snapshot import snapshot_source
    trusted_source=Path(trusted_source)
    destination=Path(destination)
    need(re.fullmatch(r"[0-9a-f]{64}",source_sha256) is not None,
         "Source SHA256 required")
    need(trusted_source.resolve()!=destination.resolve(),
         "Source/result alias forbidden")
    source=snapshot_source(trusted_source)
    need(source.source_sha256==source_sha256,"Original source SHA mismatch")
    original=ifcopenshell.open(str(trusted_source))
    need(original.schema_identifier in SCHEMAS,"Unsupported source schema")
    initial=_inherited_schema_findings(original)
    need(snapshot_source(trusted_source).source_sha256==source_sha256,
         "Source changed during defect admission")
    def audit(model):
        need(model.schema_identifier==original.schema_identifier,
             "Source/result schema mismatch")
        final=_inherited_schema_findings(model)
        need(not(final-initial),"New or altered native schema finding")
        return final
    model=_reconstruct_graph(raw,audit,audit_legacy_nulls=original.schema_identifier=="IFC4X3")
    final=audit(model)
    expected=export_model(model)
    def writer(path):
        _write_exact_native(model,path)
    def validator(path):
        reopened=ifcopenshell.open(str(path))
        need(export_model(reopened)==expected,"Reopened IFC lost entity state")
        need(audit(reopened)==final,"Schema findings changed on native reopen")
        need(snapshot_source(trusted_source).source_sha256==source_sha256,
             "Original source changed before commit")
    stage_and_commit(destination,writer,validator)
    return {
        "status":"PASS_NO_NEW_OR_ALTERED_SCHEMA_FINDINGS",
        "policy":("offline-legacy-boundary-reference-delta-v2" if
                  original.schema_identifier=="IFC4X3" else
                  "offline-owner-history-reference-delta-v1"),
        "validator_version":ifcopenshell.version,
        "source_schema_findings":sum(initial.values()),
        "candidate_schema_findings":sum(final.values()),
        "introduced_schema_findings":0,
        "resolved_schema_findings":sum((initial-final).values()),
        "native_schema_validation_passed":not final,
        "reopened_graph_equal":True,
        "source_required_for_audit_only":True,
        "original_ifc_used_to_reconstruct":False,
        "model_launch_allowed":False,
        "official_tasks_scored":0,
    }


def compile_standalone_graph(raw:bytes,destination:Path):
    """Commit a new native IFC only after re-open and exact entity-state check."""
    model=import_graph(raw)
    expected=export_model(model)
    def writer(path):
        _write_exact_native(model,path)
    def validator(path):
        reopened=ifcopenshell.open(str(path))
        need(export_model(reopened)==expected,"Reopened IFC lost entity state")
    stage_and_commit(Path(destination),writer,validator)
    return {"entity_count":len(list(model)),"schema":model.schema_identifier,
            "native_schema_validation_passed":True,"reopened_graph_equal":True,
            "original_ifc_required":False,"official_tasks_scored":0}


# v2: named XML entity elements and attributes, with a closed typed-value
# syntax. This is a lossless alternative serialization of the v1 graph,
# not gzip/base64, a source-dependent overlay, a BIM command language or
# a changed trial budget.
COMPACT_VERSION="2"


def _compact_value(node):
    tag=node.tag[len(Q):]
    if tag in ("Null","Derived"):
        _shape(node,tag,(),children=0)
        need(tag=="Null","Derived value cannot occur inside an aggregate")
        return None
    if tag=="Ref":
        _shape(node,tag,("id",),children=0)
        return "#"+str(_id(node.get("id")))
    if tag=="Typed":
        _shape(node,tag,("type",),children=1)
        return {node.get("type"):_compact_value(node[0])}
    if tag=="Aggregate":
        _shape(node,tag,())
        return [_compact_value(c) for c in node]
    need(tag in {"Text","Boolean","Integer","Real"},"Unknown compact value")
    _shape(node,tag,(),children=0,text=True)
    text=node.text or ""
    if tag=="Text":
        return "s:"+text
    try:
        value=json.loads(text)
    except (ValueError,RecursionError) as exc:
        raise StandaloneGraphError("Invalid expanded scalar") from exc
    kind={"Boolean":bool,"Integer":int,"Real":float}[tag]
    need(type(value) is kind,"Incorrect expanded scalar kind")
    if kind is float:
        need(math.isfinite(value),"Nonfinite expanded scalar")
    return value


def _compact_lexical(value):
    # XML escaping is handled by lxml, including tabs/newlines in strings.
    # Top-level strings use a literal s: or # prefix; nested strings use
    # the same prefixes inside a bounded JSON aggregate/typed value.
    if isinstance(value,str):
        return value
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False)


def _unique_json_object(pairs):
    obj={}
    for key,value in pairs:
        need(key not in obj,"Duplicate typed-value key")
        obj[key]=value
    return obj


def _compact_int(text):
    need(len(text)<=20,"Integer literal too long")
    n=int(text)
    need(abs(n)<=2**63-1,"Integer outside supported bounds")
    return n


def _compact_real(text):
    need(len(text)<=64,"Real literal too long")
    n=float(text)
    need(math.isfinite(n),"Nonfinite real")
    return n


def _reject_constant(text):
    raise StandaloneGraphError("Nonfinite JSON number")


def _read_compact_value(text):
    if text.startswith(("s:","#")):
        return text
    # The only structured syntax is JSON scalar/array or one IFC typed
    # value object. No evaluation, embedded code, or external lookup.
    try:
        return json.loads(text,object_pairs_hook=_unique_json_object,
                          parse_int=_compact_int,parse_float=_compact_real,
                          parse_constant=_reject_constant)
    except (ValueError,RecursionError) as exc:
        raise StandaloneGraphError("Invalid compact attribute value") from exc


def _expand_value(parent,value,quota,depth=0):
    quota[0]+=1
    need(quota[0]<=MAX_NODES and depth<=MAX_DEPTH-4,
         "Expanded graph exceeds node/depth quota")
    if value is None:
        _node(parent,"Null")
    elif type(value) is str:
        if value.startswith("#"):
            _node(parent,"Ref",id=str(_id(value[1:])))
        else:
            need(value.startswith("s:") and len(value[2:])<=MAX_TEXT,
                 "Text requires s: prefix")
            _node(parent,"Text").text=value[2:]
    elif type(value) is bool:
        _node(parent,"Boolean").text="true" if value else "false"
    elif type(value) is int:
        need(abs(value)<=2**63-1,"Integer outside supported bounds")
        _node(parent,"Integer").text=str(value)
    elif type(value) is float:
        need(math.isfinite(value),"Nonfinite real")
        _node(parent,"Real").text=repr(value)
    elif type(value) is list:
        n=_node(parent,"Aggregate")
        for item in value:
            _expand_value(n,item,quota,depth+1)
    elif type(value) is dict:
        need(len(value)==1,"Typed value requires exactly one IFC type")
        name,inner=next(iter(value.items()))
        need(re.fullmatch(r"Ifc[A-Za-z0-9]{1,100}",name) is not None,
             "Invalid inline IFC type name")
        n=_node(parent,"Typed",type=name)
        _expand_value(n,inner,quota,depth+1)
    else:
        raise StandaloneGraphError("Unsupported compact value")


def expand_compact_graph_xml(raw:bytes)->bytes:
    """Expand explicit v2 state to v1 using only the installed IFC schema.

    Missing optional attributes mean Null; derived attributes cannot be
    supplied. No original model, source-specific dictionary or data lookup.
    Semantic/native validation remains the existing compiler's responsibility.
    """
    root=_parse(raw)
    _shape(root,"IfcGraph",("version","schema"))
    schema_name=root.get("schema")
    need(root.get("version")==COMPACT_VERSION and schema_name in SCHEMAS,
         "Unsupported compact graph version/schema")
    need(0<len(root)<=MAX_ENTITIES,"Entity count exceeds prototype budget")
    schema=ifcopenshell.ifcopenshell_wrapper.schema_by_name(schema_name)
    expanded=etree.Element(Q+"IfcGraph",nsmap={None:NS},
                           attrib={"version":"1","schema":schema_name})
    quota=[1]
    seen=set()
    for node in root:
        need(len(node)==0 and not (node.text or "").strip(),
             "Compact entity must be a declarative leaf")
        cls=node.tag[len(Q):]
        try:
            decl=schema.declaration_by_name(cls).as_entity()
        except Exception as exc:
            raise StandaloneGraphError("Unknown compact IFC class") from exc
        need(decl is not None and decl.name()==cls and not decl.is_abstract(),
             "Invalid concrete compact IFC class")
        idx=_id(node.get("id"))
        need(idx not in seen,"Duplicate entity ID")
        seen.add(idx)
        attrs=decl.all_attributes()
        derived=decl.derived()
        allowed={a.name() for a,d in zip(attrs,derived) if not d}
        need("id" not in allowed and set(node.attrib)-{"id"}<=allowed,
             "Unknown or derived compact attribute")
        entity=_node(expanded,"Entity",id=str(idx),type=cls)
        quota[0]+=1
        for a,d in zip(attrs,derived):
            name=a.name()
            field=_node(entity,"Attribute",name=name)
            quota[0]+=1
            need(quota[0]<=MAX_NODES,"Expanded graph exceeds node quota")
            if d:
                _node(field,"Derived")
                quota[0]+=1
            elif name not in node.attrib:
                # Represent the two legacy required-null fields explicitly
                # as Null in v1; admission is exclusively the native gate.
                need(a.optional() or _legacy_null_field(schema_name,cls,name),
                     "Missing required compact attribute")
                _expand_value(field,None,quota)
            else:
                value=_read_compact_value(node.get(name))
                need(value is not None,"Use absence for optional Null")
                _expand_value(field,value,quota)
    need(quota[0]<=MAX_NODES,"Expanded graph exceeds node quota")
    result=etree.tostring(expanded,encoding="utf-8",xml_declaration=True)
    # Reuse existing strict size/depth/grammar-bound parser before native
    # reconstruction. The v2 format does not enlarge the v1 budget.
    _parse(result)
    return result


def compact_graph_xml(expanded:bytes)->bytes:
    """Encode canonical v1 export and verify exact byte-for-byte inverse."""
    root=_parse(expanded)
    _shape(root,"IfcGraph",("version","schema"))
    need(root.get("version")=="1" and root.get("schema") in SCHEMAS,
         "Expected canonical v1 source graph")
    compact=etree.Element(Q+"IfcGraph",nsmap={None:NS},
                          attrib={"version":COMPACT_VERSION,"schema":root.get("schema")})
    for entity in root:
        _shape(entity,"Entity",("id","type"))
        node=_node(compact,entity.get("type"),id=entity.get("id"))
        for attr in entity:
            _shape(attr,"Attribute",("name",),children=1)
            value=attr[0]
            if value.tag in (Q+"Null",Q+"Derived"):
                continue
            name=attr.get("name")
            need(name not in node.attrib,"Duplicate compact attribute")
            node.set(name,_compact_lexical(_compact_value(value)))
    result=etree.tostring(compact,encoding="utf-8",xml_declaration=True)
    need(expand_compact_graph_xml(result)==expanded,
         "Compact encoding must reproduce exact canonical v1 state")
    return result


def export_compact_source(source:Path)->bytes:
    return compact_graph_xml(export_source(source))


def compile_compact_graph(raw:bytes,destination:Path):
    """Strict source-independent compilation using the existing native gate."""
    return compile_standalone_graph(expand_compact_graph_xml(raw),destination)


def compile_compact_graph_source_delta(
    raw:bytes,destination:Path,*,trusted_source:Path,source_sha256:str,
):
    """Host-only calibration; inherited source findings policy is unchanged."""
    return compile_standalone_graph_source_delta(
        expand_compact_graph_xml(raw),destination,
        trusted_source=trusted_source,source_sha256=source_sha256)
