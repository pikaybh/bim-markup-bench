"""Offline source-search feasibility audit on three ALREADY exposed cases.

Search plans are generated only from public instruction and returned source
lines, using the same lexical rule for each task. Developer final documents
are used only AFTER retrieval plans are fixed, for a lower-bound edit-footprint
coverage check, never as search input. No model/provider execution.
"""
from __future__ import annotations

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

from src.runner.literal_source_search_candidate import SearchableSourceBundle,OfflineSearchTranscript
from src.runner.matched_source_access_candidate import INPUT_CAP,OUTPUT_CAP,SOURCE_NAMES,render
from src.runner.one_shot_text_transport import digest,_lines,TextSubmissionBlocked
from src.direct_markup.document_edit_candidate import editable_document
from src.runtime.ifc_snapshot import snapshot_source
from src.runtime import standalone_object_graph as o,managed_projected_state as m
from tests import test_object_graph_crud_controls as crud
from tests import test_standalone_object_graph as prior
from tools.verify_prompt_grounded_window_pair import verified_public_task_and_source
from tools.verify_public_door_delete_gate import verified_public_source
from tools.verify_prompt_grounded_spatial_wall import verified_public_input

ARMS=("D_FULL","D_MANAGED","I_NATIVE")
GUID=re.compile(r"(?<![0-9A-Za-z_$])[0-3][0-9A-Za-z_$]{21}(?![0-9A-Za-z_$])")
REF=re.compile(r'#([1-9][0-9]*)(?![0-9])')
ID=re.compile(r'\bid="([1-9][0-9]*)"')


def query(filename,terms,limit=16):
    return {"filename":filename,"terms":terms,"start":0,"limit":limit}


def search_plan(bundle):
    # Generic calibration policy, not an agent's hidden server-side feature.
    # Public GUID literals only, deduplicated in prompt order.
    terms=list(dict.fromkeys(GUID.findall(bundle.public["instruction"])))
    assert 0<len(terms)<=32
    action1={"queries":[query(n,terms) for n in SOURCE_NAMES]}
    reply1=bundle.search(action1["queries"])
    assert all(r["next_start"] is None for r in reply1["results"])
    full=reply1["results"][0]["hits"]
    # Follow ONE lexical hop, from first-page visible full.xml rows.
    # Forward references: exact literal id="N". Reverse: literal #N
    # (can match prefixes, not a semantic graph traversal). Sorted by
    # occurrence, capped uniformly before any footprint is consulted.
    forward=list(dict.fromkeys('id="'+v+'"' for h in full for v in REF.findall(h["text"])))
    reverse=list(dict.fromkeys("#"+v for h in full for v in ID.findall(h["text"])))
    all_terms=list(dict.fromkeys(forward+reverse))
    assert all_terms
    action2={"queries":[query("full.xml",all_terms[:32],limit=32)]}
    reply2=bundle.search(action2["queries"])
    return [(action1,reply1),(action2,reply2)],len(all_terms),len(terms)


def footprint(base,final):
    # Every replaced/deleted original line must be observed. For insertion,
    # require both adjacent original lines where they exist. This is a
    # conservative edit-coordinate proxy, NOT information sufficiency.
    a,b=_lines(base),_lines(final)
    required=set()
    for tag,i,j,k,l in SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if tag=="equal":continue
        required.update(range(i,j))
        if i==j:
            required.update(x for x in (i-1,i) if 0<=x<len(a))
    return required


def capture_developer_documents():
    """Separate existing developer control, untouched evaluator/runtime."""
    finals={}
    full_compile=o.compile_object_graph_source_delta
    managed_compile=m.compile_managed_state
    keys={"object-native.ifc":"WIN-UPD-DIR-A-002",
          "full-delete.ifc":"DOR-DEL-DIR-A-001","full-wall.ifc":"WAL-CRE-SPA-A-003",
          "managed-native.ifc":"WIN-UPD-DIR-A-002",
          "managed-delete.ifc":"DOR-DEL-DIR-A-001","managed-wall.ifc":"WAL-CRE-SPA-A-003"}
    def full(raw,dest,*,trusted_source,source_sha256):
        if dest.name in keys:finals[keys[dest.name],"D_FULL"]=editable_document("D_FULL",raw)
        return full_compile(raw,dest,trusted_source=trusted_source,source_sha256=source_sha256)
    def managed(source,raw,dest,*,source_sha):
        if dest.name in keys:finals[keys[dest.name],"D_MANAGED"]=editable_document("D_MANAGED",raw)
        return managed_compile(source,raw,dest,source_sha=source_sha)
    with patch.object(o,"compile_object_graph_source_delta",full), \
         patch.object(crud,"compile_managed_state",managed), \
         patch.object(prior,"compile_managed_state",managed):
        for cls,method in (
            (prior.ObjectGraphTests,"test_actual_public_window_move_three_controls"),
            (crud.ObjectGraphCRUDControls,"test_original_door_mapped_geometry_delete_three_representations"),
            (crud.ObjectGraphCRUDControls,"test_original_wall_create_two_joins_three_representations"),
        ):
            outcome=unittest.TestResult();cls(method).run(outcome)
            assert outcome.wasSuccessful(),(outcome.errors,outcome.failures)
    assert len(finals)==6
    return finals


def measure(python):
    w,ws,wd=verified_public_task_and_source()
    d,_,ds=verified_public_source()
    a,ss,sd=verified_public_input()
    bundles={}
    plans={}
    info={}
    texts={}
    for task,source,sha in ((w,ws,wd),(d,ds,snapshot_source(ds).source_sha256),(a,ss,sd)):
        key=task["task_id"]
        b=SearchableSourceBundle(source,{"task_id":key,"instruction":task["instruction"],
                                     "input_file":"input.ifc"},source_sha=sha)
        bundles[key]=b
        plan,total_terms,public_guids=search_plan(b)
        plans[key]=plan
        info[key]={"source_sha256":sha,"public_guid_count":public_guids,
                   "second_hop_available_terms":total_terms,
                   "second_hop_terms_capped":total_terms>32,
                   "pages":[[{"filename":r["filename"],"matches":r["matching_lines_from_start"],
                              "returned":len(r["hits"]),"has_more":r["next_start"] is not None}
                             for r in reply["results"]] for _,reply in plan],
                   "arms":{}}
        for arm in ARMS:
            history=[]
            texts[key+"/"+arm+"/input0"]=b.request(arm)
            for i,(action,reply) in enumerate(plan,1):
                text=render(action)
                texts[key+"/"+arm+"/output"+str(i)]=text
                history.append({"model_read_request":text,"source_read_response":reply})
                texts[key+"/"+arm+"/input"+str(i)]=b.request(arm,history=history)
        assert snapshot_source(source).source_sha256==sha
    # No developer final/footprint exists in this process until plans and
    # their exact reference request texts have been constructed.
    result=subprocess.run([python,str(ROOT/"tools/reference_tokenizer_worker.py")],
              input=render(texts).encode("utf8"),capture_output=True,timeout=90,check=True)
    counts=json.loads(result.stdout.decode("utf8"))
    assert set(counts["counts"])==set(texts)
    for k,t in texts.items():
        assert counts["counts"][k]["sha256"]==digest(t.encode("utf8"))
    finals=capture_developer_documents()
    for key,b in bundles.items():
        for arm in ARMS:
            prefix=key+"/"+arm
            row={"reference_tokens":{}}
            for enc in counts["encoding_sha256"]:
                inputs=[counts["counts"][prefix+"/input"+str(i)][enc] for i in range(3)]
                outputs=[counts["counts"][prefix+"/output"+str(i)][enc] for i in (1,2)]
                admitted=0
                for i in (1,2):
                    if sum(inputs[:i+1])<=INPUT_CAP and sum(outputs[:i])<=OUTPUT_CAP:
                        admitted=i
                    else:break
                # Re-run the actual gate against exact measured request/response
                # text, not only arithmetic admission calculations.
                lookup={texts[prefix+"/input"+str(i)]:inputs[i] for i in range(3)}
                lookup.update({texts[prefix+"/output"+str(i)]:outputs[i-1] for i in (1,2)})
                session=OfflineSearchTranscript(b,arm,lookup.__getitem__)
                assert session.start()==texts[prefix+"/input0"]
                for i,(action,_) in enumerate(plans[key],1):
                    try:
                        actual=session.read(render(action).encode("utf8"))
                    except TextSubmissionBlocked:
                        assert i==admitted+1
                        break
                    assert i<=admitted and actual==texts[prefix+"/input"+str(i)]
                receipt=session.receipt()
                assert receipt["source_reads"]==admitted
                assert receipt["reference_input_tokens"]==sum(inputs[:admitted+1])
                assert not receipt["model_launch_allowed"]
                row["reference_tokens"][enc]={"input_requests":inputs,
                    "output_search_responses":outputs,"input_total_if_two_searches":sum(inputs),
                    "search_output_total_if_two_searches":sum(outputs),
                    "admitted_searches":admitted,
                    "admitted_input_tokens":sum(inputs[:admitted+1])}
            if arm!="I_NATIVE":
                required=footprint(b.base(arm),finals[key,arm])
                name="full.xml" if arm=="D_FULL" else "managed.xml"
                row["edit_footprint_required_lines"]=len(required)
                for enc,r in row["reference_tokens"].items():
                    seen={h["line"] for _,reply in plans[key][:r["admitted_searches"]]
                          for page in reply["results"] if page["filename"]==name
                          for h in page["hits"]}
                    r["observed_required_lines"]=len(required&seen)
                    r["all_required_lines_observed"]=required<=seen
            info[key]["arms"][arm]=row
    return {"status":"OFFLINE_SEARCH_FEASIBILITY_NOT_MODEL_APPROVAL","cases":info,
            "reference_tokenizer":{k:v for k,v in counts.items() if k!="counts"},
            "reference_input_cap":INPUT_CAP,"reference_output_cap":OUTPUT_CAP,
            "actual_model_calls":0,"actual_provider_tokens":None,
            "official_tasks_scored":0,"model_launch_allowed":False,
            "protocol_registered":False,"ground_truth_opened":False,
            "footprint_is_sufficiency_proof":False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--tokenizer-python",required=True)
    p.add_argument("--write-report",action="store_true")
    p.add_argument("--check-report",action="store_true")
    args=p.parse_args()
    if not Path(args.tokenizer_python).is_absolute():p.error("Absolute tokenizer interpreter required")
    report=measure(args.tokenizer_python)
    raw=(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8")
    path=ROOT/"reports/g3_literal_search_feasibility_20261130.json"
    if args.write_report:
        with path.open("xb") as stream:stream.write(raw)
    if args.check_report:assert path.read_bytes()==raw,"Search report diverged"
    for task,row in report["cases"].items():
        print(task,"pages",row["pages"],flush=True)
        for arm,ar in row["arms"].items():
            print(arm,ar.get("edit_footprint_required_lines"),ar["reference_tokens"],flush=True)
    print("REPORT_SHA256",digest(raw),flush=True)

if __name__=="__main__":main()
