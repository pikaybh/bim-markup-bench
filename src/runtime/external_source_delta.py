"""Prospective source-bound external IFC graph compiler, not historical trial code.

Only three observed, precisely attributable defect forms are admitted. No source
data are used to reconstruct the edited graph. No model calls or grader access.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import re
import ifcopenshell
import ifcopenshell.validate
from lxml import etree
from src.runtime import standalone_ifc_graph as g
from src.runtime import standalone_object_graph as o
from src.runtime.ifc_snapshot import snapshot_source
from src.runtime.transaction import stage_and_commit

POLICY="external-source-defect-delta-v1"
def digest(raw):return sha256(raw).hexdigest()

def records(model):
    root=g._parse(g.export_model(model))
    return {int(n.get("id")):digest(etree.tostring(n,method="c14n")) for n in root}

def _usage(model,entity):
    def refs(v,path=()):
        if isinstance(v,ifcopenshell.entity_instance) and v.id()==entity.id():
            yield path
        elif isinstance(v,tuple):
            for i,x in enumerate(v):yield from refs(x,path+(i,))
    return tuple(sorted((p.id(),p.is_a(),p.attribute_name(i),path)
        for p in model.get_inverse(entity) for i,v in enumerate(p) for path in refs(v)))

def _closure(model,entity,record):
    items=tuple(sorted((x.id(),record[x.id()]) for x in model.traverse(entity)))
    g.need(len(items)<=g.MAX_ENTITIES,"Defect context too large")
    return items

def findings(model):
    log=ifcopenshell.validate.json_logger()
    ifcopenshell.validate.validate(model,log,express_rules=False)
    result=Counter()
    if not log.statements:return result
    record=records(model)
    for item in log.statements:
        entity=item.get("instance");attribute=item.get("attribute");message=item.get("message")
        g.need(item.get("level")=="error" and item.get("type")=="schema" and
            isinstance(entity,ifcopenshell.entity_instance) and entity.id()>0 and
            isinstance(message,str) and bool(message),"Unattributable native schema finding")
        if model.schema_identifier=="IFC4X3" and attribute in {
              "IfcCurveBoundedPlane.InnerBoundaries","IfcRelSpaceBoundary.RelatedBuildingElement"}:
            # Preserve the existing narrow boundary contract, including exact closure.
            key=g._legacy_boundary_key(model,item)
        elif attribute=="LastModifyingApplication" and entity.is_a()=="IfcOwnerHistory":
            target=entity.LastModifyingApplication
            g.need(isinstance(target,ifcopenshell.entity_instance) and target.id()>0 and
                   not target.is_a("IfcApplication"),"Unapproved owner-history finding")
            key=("owner-history",entity.id(),attribute,digest(message.encode()),
                 record[entity.id()],_closure(model,target,record),_usage(model,entity),_usage(model,target))
        elif attribute=="RelatedObjects" and entity.is_a()=="IfcRelAssociatesClassification":
            g.need(entity.RelatedObjects==(),"Unapproved classification finding")
            key=("empty-classification",entity.id(),attribute,digest(message.encode()),
                 _closure(model,entity,record),_usage(model,entity))
        else:raise g.StandaloneGraphError("Unapproved external native schema finding")
        result[key]+=1
    return result

def compile_external_object_graph(raw,destination,*,trusted_source,source_sha256):
    source=Path(trusted_source);dest=Path(destination)
    g.need(source.is_file() and not source.is_symlink() and
           re.fullmatch(r"[a-f0-9]{64}",source_sha256) is not None and
           source.resolve()!=dest.resolve(),"Invalid source binding")
    def source_check():
        g.need(snapshot_source(source).source_sha256==source_sha256,"Original source SHA mismatch")
    source_check()
    original=ifcopenshell.open(str(source))
    initial=findings(original);source_check()
    def audit(model):
        g.need(model.schema_identifier==original.schema_identifier,"Source/result schema mismatch")
        final=findings(model)
        g.need(not(final-initial),"New or altered external native schema finding")
        return final
    # Same literal declarative graph, no original entity injection or repair.
    expanded=g.expand_compact_graph_xml(o.expand_object_graph(raw))
    model=g._reconstruct_graph(expanded,audit,audit_legacy_nulls=original.schema_identifier=="IFC4X3")
    final=audit(model);expected=g.export_model(model)
    def writer(path):g._write_exact_native(model,path,force_exact=True)
    def validate(path):
        reopened=ifcopenshell.open(str(path))
        g.need(g.export_model(reopened)==expected,"Reopened IFC lost entity state")
        g.need(audit(reopened)==final,"Schema findings changed on native reopen")
        source_check()
    stage_and_commit(dest,writer,validate)
    source_check()
    return {"policy":POLICY,"status":"PASS_NO_NEW_OR_ALTERED_SCHEMA_FINDINGS",
        "source_schema_findings":sum(initial.values()),"candidate_schema_findings":sum(final.values()),
        "introduced_schema_findings":0,"resolved_schema_findings":sum((initial-final).values()),
        "native_schema_validation_passed":not final,"reopened_graph_equal":True,
        "source_required_for_audit_only":True,"original_ifc_used_to_reconstruct":False,
        "model_launch_allowed":False,"official_tasks_scored":0}
