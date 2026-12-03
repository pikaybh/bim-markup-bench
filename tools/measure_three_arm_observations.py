"""Measure known exposed source observations with local reference BPE only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))

from src.runner.matched_source_access_candidate import (
    MatchedSourceBundle,INPUT_CAP,OUTPUT_CAP,SOURCE_NAMES,render,
)
from src.runner.one_shot_text_transport import digest
from src.runtime.ifc_snapshot import snapshot_source
from tools.verify_prompt_grounded_window_pair import verified_public_task_and_source
from tools.verify_public_door_delete_gate import verified_public_source
from tools.verify_prompt_grounded_spatial_wall import verified_public_input


def measure(python):
    window,ws,wd=verified_public_task_and_source()
    door,_,ds=verified_public_source()
    wall,ss,sd=verified_public_input()
    cases=((window,ws,wd),(door,ds,snapshot_source(ds).source_sha256),(wall,ss,sd))
    texts={}
    case_info={}
    for task,source,sha in cases:
        public={k:task[k] for k in ("task_id","instruction")}
        public["input_file"]="input.ifc"
        b=MatchedSourceBundle(source,public,source_sha=sha)
        key=public["task_id"]
        case_info[key]={"source_sha256":sha,"source_catalog":b.shared()["source_catalog"]}
        for name in SOURCE_NAMES:
            texts[key+"/file/"+name]=b.files[name].raw.decode("utf8")
        # Complete static one-shot request contains IDENTICAL three source
        # texts in every arm; no hidden selection or truncation.
        for arm in ("D_FULL","D_MANAGED","I_NATIVE"):
            texts[key+"/static/"+arm]=b.request(arm,complete=True)
            texts[key+"/catalog/"+arm]=b.request(arm)
        # Same deterministic first page for all arms, NOT task-relevant
        # selection. Repeated prompt/history accounted for separately.
        action=render({"filename":"full.xml","start":0,"end":32})
        reply=b.read("full.xml",0,32)
        texts[key+"/sample_read_action"]=action
        for arm in ("D_FULL","D_MANAGED","I_NATIVE"):
            texts[key+"/after_first_page/"+arm]=b.request(arm,history=(
                {"model_read_request":action,"source_read_response":reply},))
        assert snapshot_source(source).source_sha256==sha
    result=subprocess.run([python,str(ROOT/"tools/reference_tokenizer_worker.py")],
                input=render(texts).encode("utf8"),capture_output=True,timeout=90,check=True)
    counts=json.loads(result.stdout.decode("utf8"))
    assert set(counts["counts"])==set(texts)
    for key,raw in texts.items():
        row=counts["counts"][key]
        assert row["sha256"]==digest(raw.encode("utf8"))
        assert row["utf8_bytes"]==len(raw.encode("utf8"))
    rows=counts["counts"]
    for key,info in case_info.items():
        info["static_reference_cap_pass"]={}
        info["first_page_cumulative_reference_input_tokens"]={}
        for arm in ("D_FULL","D_MANAGED","I_NATIVE"):
            info["static_reference_cap_pass"][arm]={
                enc:rows[key+"/static/"+arm][enc]<=INPUT_CAP
                for enc in counts["encoding_sha256"]}
            info["first_page_cumulative_reference_input_tokens"][arm]={
                enc:rows[key+"/catalog/"+arm][enc]+rows[key+"/after_first_page/"+arm][enc]
                for enc in counts["encoding_sha256"]}
    return {"status":"OFFLINE_REFERENCE_MEASUREMENT_NOT_MODEL_APPROVAL",
            "reference_tokenizer":{k:v for k,v in counts.items() if k!="counts"},
            "reference_counts":rows,"cases":case_info,
            "input_cap":INPUT_CAP,"output_cap":OUTPUT_CAP,
            "actual_provider_tokens":None,"provider_calls":0,
            "model_launch_allowed":False,"protocol_registered":False,
            "official_tasks_scored":0,"ground_truth_opened":False}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--tokenizer-python",required=True,help="Absolute interpreter with cached tiktoken 0.8.0")
    p.add_argument("--write-report",action="store_true")
    p.add_argument("--check-report",action="store_true")
    args=p.parse_args()
    if not Path(args.tokenizer_python).is_absolute():p.error("Explicit absolute tokenizer interpreter path required")
    report=measure(args.tokenizer_python)
    canonical=json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
    path=ROOT/"reports/g3_three_arm_reference_source_observations_20261130.json"
    if args.write_report:
        with path.open("xb") as stream:stream.write(canonical.encode("utf8"))
    if args.check_report:
        assert path.read_bytes()==canonical.encode("utf8"),"Reference report diverged"
    for key,info in report["cases"].items():
        print(key,flush=True)
        for name in SOURCE_NAMES:
            row=report["reference_counts"][key+"/file/"+name]
            print(name,row["utf8_bytes"],row["cl100k_base"],row["o200k_base"])
        for arm in ("D_FULL","D_MANAGED","I_NATIVE"):
            row=report["reference_counts"][key+"/static/"+arm]
            print(arm,"STATIC",row["cl100k_base"],row["o200k_base"],
                  "FIRST_PAGE_CUMULATIVE",info["first_page_cumulative_reference_input_tokens"][arm])
    print("REPORT_SHA256",digest(canonical.encode("utf8")),flush=True)


if __name__=="__main__":main()
