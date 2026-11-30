"""Compare compact source retrieval and full developer submission accounting.

Exposed calibration cases only. Fixed source-only lexical policy is generated
before developer output capture. No answer drives a retrieval choice.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

from src.runner.compact_source_access_candidate import CompactSourceBundle,CompactReadTranscript
from src.runner.matched_source_access_candidate import INPUT_CAP,OUTPUT_CAP,render
from src.runner.one_shot_text_transport import TextSubmissionBlocked,digest
from src.runtime.ifc_snapshot import snapshot_source
from tests.test_one_shot_text_transport import developer_diff
from tools.measure_literal_search_feasibility import (
    ARMS,GUID,REF,ID,footprint,capture_developer_documents,
    verified_public_task_and_source,verified_public_source,verified_public_input,
)


def query(name,terms,mode="token",limit=64):
    return {"filename":name,"terms":terms,"mode":mode,"start":0,"limit":limit}


def read(name,start,end):
    return {"filename":name,"start":start,"end":end}


def terms(hits):
    # Uniform lexical forward/reverse reference strings; never semantic
    # traversal or task-derived relation type selection.
    forward=['id="'+v+'"' for h in hits for v in REF.findall(h["text"])]
    reverse=["#"+v for h in hits for v in ID.findall(h["text"])]
    return list(dict.fromkeys(forward+reverse))


def policy(b):
    ids=list(dict.fromkeys(GUID.findall(b.public["instruction"])))
    assert 0<len(ids)<=32
    doc=b.files["managed.xml"]
    # Small source views are cheap to read in full. Same decision for all
    # tasks/arms based ONLY on catalog size; no task-dependent selection.
    end=len(doc.lines) if len(doc.lines)<=64 and len(doc.raw)<=8192 else min(32,len(doc.lines))
    a={"queries":[query("full.xml",ids),query("full.xml",["</Objects>","</Resources>"],"literal")],
       "ranges":[read("managed.xml",0,end)]}
    first=b.batch(a)
    plan=[(a,first)]
    known=terms(first["results"][0]["hits"])
    size=len(b.files["full.xml"].lines)
    anchors=[read("full.xml",max(0,h["line"]-1),min(size,h["line"]+2))
             for h in first["results"][1]["hits"]]
    a={"queries":[query("full.xml",known[:32])] if known else [],"ranges":anchors[:8]}
    second=b.batch(a);plan.append((a,second))
    prior=set(known[:32])
    new=[t for t in terms(second["results"][0]["hits"]) if t not in prior] if known else []
    if new:
        a={"queries":[query("full.xml",new[:32])],"ranges":[]}
        try:plan.append((a,b.batch(a)))
        except TextSubmissionBlocked:pass
    return plan


def seen_lines(plan,name):
    seen=set()
    for _,reply in plan:
        for page in reply["results"]:
            if page["filename"]==name:seen.update(h["line"] for h in page["hits"])
        for page in reply["ranges"]:
            if page["filename"]==name:seen.update(range(page["start"],page["end"]))
    return seen


def measure(python):
    w,ws,wd=verified_public_task_and_source()
    d,_,ds=verified_public_source()
    a,ss,sd=verified_public_input()
    bundles={};plans={};texts={};info={}
    for task,source,sha in ((w,ws,wd),(d,ds,snapshot_source(ds).source_sha256),(a,ss,sd)):
        key=task["task_id"]
        b=CompactSourceBundle(source,{"task_id":key,"instruction":task["instruction"],
                                      "input_file":"input.ifc"},source_sha=sha)
        bundles[key]=b
        plan=policy(b);plans[key]=plan
        info[key]={"source_sha256":sha,"candidate_rounds":len(plan),"arms":{},
                   "pages":[{"search_hits":[len(p["hits"]) for p in reply["results"]],
                             "search_has_more":[p["next_start"] is not None for p in reply["results"]],
                             "range_lines":[p["end"]-p["start"] for p in reply["ranges"]]}
                            for _,reply in plan]}
        for arm in ARMS:
            prefix=key+"/"+arm
            history=[]
            texts[prefix+"/input0"]=b.request(arm)
            for i,(action,reply) in enumerate(plan,1):
                text=render(action);texts[prefix+"/output"+str(i)]=text
                history.append({"model_read_request":text,"source_read_response":reply})
                texts[prefix+"/input"+str(i)]=b.request(arm,history=history)
        assert snapshot_source(source).source_sha256==sha
    # Only now obtain reference answers for after-the-fact coverage and
    # output replay. They cannot affect the already fixed plans.
    finals=capture_developer_documents()
    for (key,arm),final in finals.items():
        raw,_=developer_diff("building.xml",bundles[key].base(arm),final)
        texts[key+"/"+arm+"/final"]=raw.decode("utf8")
    result=subprocess.run([python,str(ROOT/"tools/reference_tokenizer_worker.py")],
                input=render(texts).encode("utf8"),capture_output=True,timeout=90,check=True)
    counts=json.loads(result.stdout.decode("utf8"))
    assert set(counts["counts"])==set(texts)
    for k,t in texts.items():
        assert counts["counts"][k]["sha256"]==digest(t.encode("utf8"))
    old=json.loads((ROOT/"reports/g3_literal_search_feasibility_20261130.json").read_text("utf8"))
    for key,b in bundles.items():
        for arm in ARMS:
            prefix=key+"/"+arm;plan=plans[key]
            row={"reference_tokens":{}}
            if arm!="I_NATIVE":
                required=footprint(b.base(arm),finals[key,arm])
                name="full.xml" if arm=="D_FULL" else "managed.xml"
                row["edit_footprint_required_lines"]=len(required)
                row["developer_submission_bytes"]=len(texts[prefix+"/final"].encode("utf8"))
            for enc in counts["encoding_sha256"]:
                inputs=[counts["counts"][prefix+"/input"+str(i)][enc] for i in range(len(plan)+1)]
                outputs=[counts["counts"][prefix+"/output"+str(i)][enc] for i in range(1,len(plan)+1)]
                final_n=counts["counts"][prefix+"/final"][enc] if arm!="I_NATIVE" else None
                lookup={texts[prefix+"/input"+str(i)]:v for i,v in enumerate(inputs)}
                lookup.update({texts[prefix+"/output"+str(i+1)]:v for i,v in enumerate(outputs)})
                if final_n is not None:lookup[texts[prefix+"/final"]]=final_n
                alternatives={}
                # Separate fixed two- and three-round protocols. No
                # clairvoyant early stopping on answer coverage.
                for n in (2,3):
                    if n>len(plan):continue
                    session=CompactReadTranscript(b,arm,lookup.__getitem__)
                    assert session.start()==texts[prefix+"/input0"]
                    rejected=False
                    for i,(action,_) in enumerate(plan[:n],1):
                        try:actual=session.read(render(action).encode("utf8"))
                        except TextSubmissionBlocked:
                            rejected=True;break
                        assert actual==texts[prefix+"/input"+str(i)]
                    receipt=session.receipt()
                    item={"planned_rounds":n,"admitted_rounds":receipt["source_reads"],
                          "input_tokens":receipt["reference_input_tokens"],
                          "search_output_tokens":receipt["reference_output_tokens"],
                          "planned_input_tokens":sum(inputs[:n+1]),
                          "search_rejected":rejected}
                    if arm!="I_NATIVE":
                        observed=required & seen_lines(plan[:receipt["source_reads"]],name)
                        item["observed_required_lines"]=len(observed)
                        item["all_required_lines_observed"]=observed==required
                        item["developer_final_tokens"]=final_n
                        item["combined_output_if_submitted"]=sum(outputs[:n])+final_n
                        item["developer_replay_accepted"]=False
                        if not rejected:
                            try:
                                final=session.submit(texts[prefix+"/final"].encode("utf8"))
                                assert final==finals[key,arm]
                                item["developer_replay_accepted"]=True
                            except TextSubmissionBlocked:pass
                        item["measured_output_tokens"]=session.receipt()["reference_output_tokens"]
                    alternatives[str(n)]=item
                row["reference_tokens"][enc]={"initial":inputs[0],
                    "previous_initial":old["cases"][key]["arms"][arm]["reference_tokens"][enc]["input_requests"][0],
                    "previous_two_round_input":old["cases"][key]["arms"][arm]["reference_tokens"][enc]["input_total_if_two_searches"],
                    "previous_observed_required_lines":old["cases"][key]["arms"][arm]["reference_tokens"][enc].get("observed_required_lines"),
                    "alternatives":alternatives}
            info[key]["arms"][arm]=row
    return {"status":"OFFLINE_COMPACT_RETRIEVAL_CALIBRATION_NOT_MODEL_APPROVAL","cases":info,
            "reference_tokenizer":{k:v for k,v in counts.items() if k!="counts"},
            "reference_input_cap":INPUT_CAP,"reference_output_cap":OUTPUT_CAP,
            "model_launch_allowed":False,"actual_model_calls":0,"actual_provider_tokens":None,
            "official_tasks_scored":0,"ground_truth_opened":False,"protocol_registered":False,
            "footprint_is_sufficiency_proof":False,"native_final_submission_measured":False,
            "reference_notes_read_in_calibration":False}


def main():
    p=argparse.ArgumentParser();p.add_argument("--tokenizer-python",required=True)
    p.add_argument("--write-report",action="store_true");p.add_argument("--check-report",action="store_true")
    args=p.parse_args()
    if not Path(args.tokenizer_python).is_absolute():p.error("Absolute tokenizer interpreter required")
    report=measure(args.tokenizer_python)
    raw=(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8")
    path=ROOT/"reports/g3_compact_retrieval_calibration_20261130.json"
    if args.write_report:
        with path.open("xb") as stream:stream.write(raw)
    if args.check_report:assert path.read_bytes()==raw,"Report differs"
    for key,case in report["cases"].items():
        print(key,case["pages"],flush=True)
        for arm,row in case["arms"].items():
            print(arm,row.get("edit_footprint_required_lines"),row["reference_tokens"]["o200k_base"],flush=True)
    print("REPORT_SHA256",digest(raw),flush=True)

if __name__=="__main__":main()
