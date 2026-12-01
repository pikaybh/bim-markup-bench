"""Offline prospective v2 request and execution binding.

Same 11 original tasks, explicitly a post-hoc development retest. No provider
transport, credentials, or candidate execution on import or manifest creation.
"""
import json,os
from pathlib import Path
from tempfile import TemporaryDirectory
from tools import external_bim_edit_cohort_live as c
from tools import reference_transport_admission as a
from tools import probe_external_python_api as api
from src.runner.matched_source_access_candidate import render,_source_lines
from src.runner.own_common_runner import reference_counts
from src.runner.own_pilot_protocol_candidate import count_request
from src.runner.one_shot_text_transport import digest,need,TextSubmissionBlocked
from src.runner.generated_candidate import MAX_RESULT_BYTES
from src.runtime import managed_projected_state as managed
from src.runtime import external_source_delta as full
from src.runtime import external_managed_state as extended
from src.runtime.ifc_projection import project_ifc
from src.runtime.xml_parser import parse_xml
from src.runtime.binder import bind_document
from src.runtime.semantic_graph import graph_diff
from src.direct_markup.document_edit_candidate import canonical_document
from src.runner import external_worker_diagnostics as native

ROOT=c.s.ROOT
PROTOCOL="EXTERNAL-BIM-EDIT-11-TASK-DEVELOPMENT-V2"
MANIFEST=ROOT/"manifests/external_bim_edit_development_v2.json"
GUIDE=ROOT/"spec/external_declarative_authoring_reference_v1.md"
HISTORICAL=ROOT/"reports/external_bim_edit_11_task_actual_20261201.json"
HISTORICAL_SHA="e25cf0d03cc3a531d062f3fab2c4516390214d31b3aea7dd7977040137c5dab9"
PYTHON_SHA="16b22e79a1056f57b03f07804dd340033b09f8fdb406e0aae5810d6b10556318"
ENGINE_FILES=("src/runtime/external_source_delta.py","src/runtime/external_managed_state.py",
    "src/runtime/external_space_dependencies.py","src/runtime/external_space_topology.py",
    "src/runtime/standalone_ifc_graph.py","src/runtime/managed_projected_state.py",
    "src/runtime/compiler.py","src/runner/external_worker_diagnostics.py",
    "src/runner/generated_candidate.py","src/runner/own_crud_isolated_worker.py",
    "src/imperative_control/tool_policy.py","src/evaluation/bim_edit_scorer.py",
    "tools/reference_transport_admission.py","tools/exact_text_replacement_candidate.py",
    "tools/external_bim_edit_v2_candidate.py")

def stable_env():
    need(not any(k.startswith("BMB_V0") and v for k,v in os.environ.items()),"Unfrozen legacy compiler override")

class Inputs:
    def __init__(self):
        need(digest(HISTORICAL.read_bytes())==HISTORICAL_SHA,"Historical report drift")
        need(digest(api.REFERENCE.read_bytes())==PYTHON_SHA,"Python guide drift")
        stable_env()
        self.original=c.Inputs()
        self.order=self.original.order;self.by_slot=self.original.by_slot
        self.requests={};self.entries={};self.common={}
        for slot in self.order:
            item,arm=self.by_slot[slot];tid=slot.split("/")[0]
            req=json.loads(json.dumps(self.original.requests[slot]))
            payload=json.loads(req["input"]);shared=payload["shared"]
            shared["source_text"]["python.md"]=api.REFERENCE.read_text(encoding="utf8")
            shared["source_text"]["external_declarative.md"]=GUIDE.read_text(encoding="utf8")
            shared["source_catalog"]=[{"filename":n,"sha256":digest(t.encode()),"utf8_bytes":len(t.encode()),
                "line_count":len(_source_lines(t.encode()))} for n,t in shared["source_text"].items()]
            shared["guidance"]+=" Read external_declarative.md and the updated python.md. The designated arm and literal submission syntax remain unchanged."
            sha=digest(render(shared).encode())
            need(tid not in self.common or self.common[tid]==sha,"Shared input drift")
            self.common[tid]=sha
            req["input"]=render(payload)
            self.requests[slot]=req
            self.entries[slot]={"source_sha256":item.bundle.source_sha,"base_sha256":digest(item.bundle.base(arm)),
                "shared_sha256":sha,"request_sha256":digest(render(req).encode()),
                "count_request_sha256":digest(render(count_request(req)).encode())}
            need(self.entries[slot]["request_sha256"]!=self.original.entries[slot]["request_sha256"],"Unchanged old request")
        need(len(self.order)==33 and len(self.common)==11,"Task roster drift")
    def manifest(self,tokenizer):
        counts={}
        for tid in self.common:
            keys=[k for k in self.order if k.startswith(tid+"/")]
            r=reference_counts(tokenizer,{k:self.requests[k]["instructions"]+"\n"+self.requests[k]["input"] for k in keys})
            counts.update({k:{enc:r["counts"][k][enc] for enc in r["encoding_sha256"]} for k in keys})
        entries={k:{**e,"local_tokens":counts[k]} for k,e in self.entries.items()}
        peak=max(v for t in counts.values() for v in t.values())
        need(peak<=c.screen.INPUT_CAP,"New request exceeds reference token cap")
        return {"status":"OFFLINE_DEVELOPMENT_RETEST_CANDIDATE_NOT_EXECUTION_AUTHORIZED","protocol":PROTOCOL,
            "historical_result_sha256":HISTORICAL_SHA,"source_screen_sha256":c.SCREEN_SHA,"publisher_identity_sha256":c.RIGHTS_SHA,
            "task_count":11,"slots":33,"order":list(self.order),"arms":entries,"common_sha256":self.common,
            "reference_sha256":{"python.md":PYTHON_SHA,"external_declarative.md":digest(GUIDE.read_bytes())},
            "engine_sha256":{f:digest((ROOT/f).read_bytes()) for f in ENGINE_FILES},
            "model":c.p.MODEL,"worker_image":native.worker.IMAGE_ID,"input_token_cap":c.screen.INPUT_CAP,
            "output_token_cap":c.screen.OUTPUT_CAP,"result_ifc_byte_cap_all_arms":MAX_RESULT_BYTES,
            "native_wall_seconds":15,"xml_deadline_seconds":180,"max_reference_tokens":peak,
            "reserve_micro_per_slot":c.RESERVE,"total_hypothetical_reserve_micro":33*c.RESERVE,
            "reference_token_totals":{enc:sum(t[enc] for t in counts.values()) for enc in next(iter(counts.values()))},
            "provider_calls":0,"approved_spend_usd":"0","historical_scores_changed":False,
            "same_tasks_seen_during_development":True,"confirmatory_or_heldout":False,"official_equivalence":False,
            "collection_implemented":False,"candidate_execution_authorized":False}

def managed_route(source,raw,sha):
    p=project_ifc(source)
    before=bind_document(parse_xml(p.xml,expected_source_sha256=sha),projection=p)
    restored=managed.restore_projected_final_state(source,raw,source_sha=sha)
    after=bind_document(parse_xml(restored,expected_source_sha256=sha),projection=p,verify_native_edges=False)
    delta=graph_diff(before.graph,after.graph)
    old=before.graph.by_id();new=after.graph.by_id()
    kinds=[old[k].kind for k in (*delta.changed_nodes,*delta.removed_nodes)]+[new[k].kind for k in delta.added_nodes]
    additions=[new[k].kind for k in delta.added_nodes]
    return "EXTENDED_MANAGED" if "Space" in kinds or sorted(additions)==["Door","Opening"] else "LEGACY_MANAGED"

class Document(a.FactorialDocument):
    def compile_accepted(self,destination):
        need(self._accepted is not None and not self._compile_attempted,"No accepted text or compile attempt already consumed")
        self._compile_attempted=True
        self._session.check_deadline();self._check_source();stable_env()
        dest=Path(destination)
        need(dest.parent.is_dir() and not dest.parent.is_symlink() and not dest.exists() and not dest.is_symlink() and dest.resolve()!=self._source.resolve(),"Fresh result required")
        raw=canonical_document(self.arm,self._accepted.final_bytes)
        with TemporaryDirectory(prefix=".v2-native-",dir=dest.parent) as t:
            staged=Path(t)/"result.ifc"
            route="FULL_SOURCE_DELTA" if self.arm=="D_FULL" else managed_route(self._source,raw,self._source_sha)
            if route=="FULL_SOURCE_DELTA":
                full.compile_external_object_graph(raw,staged,trusted_source=self._source,source_sha256=self._source_sha)
            elif route=="EXTENDED_MANAGED":
                extended.compile_managed_external(self._source,raw,staged,source_sha=self._source_sha)
            else:
                managed.compile_managed_state(self._source,raw,staged,source_sha=self._source_sha)
            self._check_source();self._session.check_deadline()
            need(staged.is_file() and not staged.is_symlink() and 0<staged.stat().st_size<=MAX_RESULT_BYTES,"Common final IFC byte cap exceeded")
            result_sha=digest(staged.read_bytes());os.link(staged,dest,follow_symlinks=False)
        return {"route":route,"result_sha256":result_sha,"result_bytes":dest.stat().st_size,"compiler_attempts":1}

def admit(item,arm,submission):
    base=item.bundle.base(arm)
    session=a.native_session("exact") if arm=="I_NATIVE" else Document(arm,item.source,source_sha=item.bundle.source_sha,transport="exact")
    need(arm=="I_NATIVE" or session.base==base,"Original editable bytes drift")
    if arm=="D_FULL":
        env=c.crud.loads(submission);visible=item.views["full.xml"].decode("utf8")
        need(all(type(h["old"]) is str and h["old"] and h["old"] in visible and
              "WITHHELD metadata" not in h["old"] and "WITHHELD metadata" not in h["new"] for h in env["edits"]),"Anchor includes withheld record")
    accepted=session.submit(submission)
    if arm=="D_FULL":c.s.protected_graph_unchanged(base,accepted.final_bytes,item.protected_ids)
    return session,accepted

def execute_reviewed_native(item,accepted,reviewed_script_sha,attempt_dir):
    need(accepted.final_sha256==reviewed_script_sha==digest(accepted.final_bytes),"Separate exact review pin required")
    return native.run_reviewed_attempt(source=item.source,source_sha=item.bundle.source_sha,
        script=accepted.final_bytes,reviewed_script_sha=reviewed_script_sha,attempt_dir=attempt_dir)

def score_sealed(*,source,source_sha,reference,reference_sha,result,result_sha,task):
    # Trusted grader-only function. No candidate text or model access.
    from src.evaluation.bim_edit_scorer import score_ifc_result
    source,reference,result=map(Path,(source,reference,result))
    need(len({p.resolve() for p in (source,reference,result)})==3,"Aliased grading paths")
    need(all(p.is_file() and not p.is_symlink() and digest(p.read_bytes())==sha for p,sha in ((source,source_sha),(reference,reference_sha),(result,result_sha))),"Sealed grader input drift")
    need(0<result.stat().st_size<=MAX_RESULT_BYTES,"Common final IFC byte cap exceeded")
    g=score_ifc_result(source_ifc=source,ground_truth_ifc=reference,result_ifc=result,task=task)
    need(all(digest(p.read_bytes())==sha for p,sha in ((source,source_sha),(reference,reference_sha),(result,result_sha))),"Grading changed artifact")
    return g

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--tokenizer-python",required=True,type=Path);args=p.parse_args()
    need(not MANIFEST.exists(),"Frozen manifest exists")
    report=Inputs().manifest(args.tokenizer_python)
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    with MANIFEST.open("xb") as f:f.write(raw)
    print("MANIFEST_SHA256",digest(raw),flush=True)
    print("SUMMARY",json.dumps({k:v for k,v in report.items() if k not in ("arms","order","common_sha256","engine_sha256")},sort_keys=True),flush=True)
