"""Experimental self-contained IFC entity-graph XML, offline calibration only.

Unlike the v0.1 managed projection this has no IFC backing file at import.
All forward explicit attributes are represented as typed declarative state.
This is deliberately a low-level IFC graph, not a usable high-level BIXML
language or a claim of complete support for all IFC schemas/constructs.
No model/provider invocation. No external files, raw STEP or command lists.
"""
from __future__ import annotations
import math
import re
from pathlib import Path

import ifcopenshell
import ifcopenshell.validate
from lxml import etree

from src.runtime.transaction import stage_and_commit

NS="urn:bim-markup-bench:experimental:standalone-ifc-graph:v1"
Q="{"+NS+"}"
SCHEMAS={"IFC4","IFC4X3_ADD2"}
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

def import_graph(raw:bytes):
    """Two-pass typed IFC reconstruction, requiring no original source."""
    root=_parse(raw)
    _shape(root,"IfcGraph",("version","schema"))
    name=root.get("schema")
    need(root.get("version")=="1" and name in SCHEMAS,"Unsupported graph version/schema")
    need(0<len(root)<=MAX_ENTITIES,"Entity count exceeds limit")
    schema=ifcopenshell.ifcopenshell_wrapper.schema_by_name(name)
    model=ifcopenshell.file(schema=name)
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
                need(value is not None or definition.optional(),"Required attribute absent")
                if value is not None:
                    e[i]=value
        guids=[e.GlobalId for e in model.by_type("IfcRoot")]
        need(len(guids)==len(set(guids)),"Duplicate IFC GlobalId")
        logger=ifcopenshell.validate.json_logger()
        ifcopenshell.validate.validate(model,logger,express_rules=False)
        need(not logger.statements,"Native IFC schema validation rejected graph")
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

def compile_standalone_graph(raw:bytes,destination:Path):
    """Commit a new native IFC only after re-open and exact entity-state check."""
    model=import_graph(raw)
    expected=export_model(model)
    def writer(path):
        model.write(str(path))
    def validator(path):
        reopened=ifcopenshell.open(str(path))
        need(export_model(reopened)==expected,"Reopened IFC lost entity state")
    stage_and_commit(Path(destination),writer,validator)
    return {"entity_count":len(list(model)),"schema":model.schema_identifier,
            "native_schema_validation_passed":True,"reopened_graph_equal":True,
            "original_ifc_required":False,"official_tasks_scored":0}
