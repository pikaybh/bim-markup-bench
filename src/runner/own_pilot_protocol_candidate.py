"""Prospective OWN pilot protocol: render and replay receipts, never dispatch.

The proposed snapshot/price/cap are NOT owner approval. No SDK client,
network, credentials, or candidate execution. The old 36/108-slot design
and existing OWN calibration runner remain unchanged.
"""
from __future__ import annotations
from decimal import Decimal
import json
import re

from src.runner import own_common_runner as own
from src.runner.one_shot_text_transport import (
    apply_text_submission, digest, MAX_SUBMISSION_BYTES, need,
)
from src.runner.matched_source_access_candidate import INPUT_CAP,OUTPUT_CAP,render
from src.imperative_control.tool_policy import preflight_generated_python
from src.direct_markup.document_edit_candidate import OfflineDeclarativeDocument

MODEL="gpt-6-luna"
PROTOCOL_ID="OWN-G3-PILOT-LUNA-PROPOSED-V2"
MANIFEST_PATH="configs/own_g3_pilot_luna_proposed_v2.json"
INPUT_RATE=Decimal("0.10")
OUTPUT_RATE=Decimal("0.50")
PROPOSED_CAP=Decimal("0.02")
QUOTE_DATE="2026-11-30"
PRICE_URL="https://developers.openai.com/api/docs/models/gpt-6-luna"
SYSTEM=("Use only the supplied public OWN task and source text. Return exactly one "
        "literal JSON file-edit envelope, no Markdown fences or explanation. "
        "No external tools, feedback, or additional requests.")
# Fixed before any model response; one task is smoke test only.
ORDER=("D_MANAGED","I_NATIVE","D_FULL")


def estimated_cost(i,o):
    return (Decimal(i)*INPUT_RATE+Decimal(o)*OUTPUT_RATE)/Decimal(1000000)


def request(bundle,arm):
    need(arm in own.ARMS,"Unknown arm")
    return {"model":MODEL,"instructions":SYSTEM,"input":own.packet(bundle,arm),
            "max_output_tokens":OUTPUT_CAP,"reasoning":{"effort":"low"},
            "tools":[],"tool_choice":"none","truncation":"disabled","store":False,
            "service_tier":"default","stream":False,"background":False,
            "text":{"format":{"type":"text"}}}


def count_request(req):
    # The token-count endpoint is NOT called by this module. Future approved
    # transport must obtain provider count for the exact input/instructions,
    # snapshot and tool/truncation settings before any inference.
    return {k:req[k] for k in ("model","instructions","input","tools",
                             "tool_choice","truncation","reasoning","text")}


def make_manifest(tokenizer_python):
    b=own.prepare()
    reqs={a:request(b,a) for a in ORDER}
    # Local counts on explicitly rendered instructions and input, not the
    # serialized wire JSON and not exact provider message framing.
    texts={a:reqs[a]["instructions"]+"\n"+reqs[a]["input"] for a in ORDER}
    measured=own.reference_counts(tokenizer_python,texts)
    arms={}
    for arm,req in reqs.items():
        row=measured["counts"][arm]
        arms[arm]={"request_sha256":digest(render(req).encode()),
                   "count_request_sha256":digest(render(count_request(req)).encode()),
                   "local_render_sha256":row["sha256"],
                   "local_reference_tokens":{e:row[e] for e in measured["encoding_sha256"]},
                   "provider_input_count":None}
        need(all(v<=INPUT_CAP for v in arms[arm]["local_reference_tokens"].values()),
             "Local reference cap exceeded")
    reserve=estimated_cost(INPUT_CAP,OUTPUT_CAP)*len(ORDER)
    need(reserve<=PROPOSED_CAP,"Proposed budget below reserve")
    return {
        "protocol_id":PROTOCOL_ID,
        "status":"PROPOSED_NOT_APPROVED_COLLECTION_IMPLEMENTED",
        "scope":"ONE_OWN_SYNTHETIC_TASK_SMOKE_TEST",
        "task_id":own.TASK["task_id"],"source_sha256":b.source_sha,
        "configured_model_candidate":MODEL,"model_access_verified_at_manifest_build":False,
        "price_quote_date":QUOTE_DATE,"price_reference":PRICE_URL,
        "input_usd_per_million":str(INPUT_RATE),"output_usd_per_million":str(OUTPUT_RATE),
        "proposed_cap_usd":str(PROPOSED_CAP),"max_standard_token_cost_usd":str(reserve),
        "approved":False,"approved_spend_usd":"0","provider_calls":0,
        "provider_token_count_calls":0,"actual_provider_tokens":None,
        "input_cap":INPUT_CAP,"output_cap_including_reasoning":OUTPUT_CAP,
        "submission_byte_cap":MAX_SUBMISSION_BYTES,
        "order":list(ORDER),"generation_attempts_per_arm":1,"retries":0,
        "feedback_rounds":0,"concurrency":1,"source_tool_calls":0,
        "generation_timeout_seconds":90,"local_evaluation_admission_seconds":180,
        "python_worker_timeout_seconds":15,"runtime_environment_matched":False,
        "reference_tokenizer":{k:v for k,v in measured.items() if k!="counts"},
        "arms":arms,"model_generated_python_authorized":False,
        "live_transport_implemented":True,"model_launch_allowed":False,
        "official_tasks_scored":0,"frozen_original_plan_changed":False,
        "required_before_collection":["OWNER_APPROVAL_MODEL_BUDGET_AND_OWN_SOURCE_TRANSFER",
          "VERIFY_MODEL_ACCESS_AND_SDK","EXACT_PROVIDER_INPUT_COUNT"],
        "required_before_evaluation":["MODEL_GENERATED_PYTHON_EXECUTION_GATE",
          "MODEL_OUTPUT_COMPILATION_AND_GRADING"],
    }


class ReceiptReplay:
    """Offline simulation of one ordered run; no real money or dispatch.

    Reserve all three worst-case standard token envelopes prospectively.
    Any ambiguous usage or identity halts the remaining arms. Known malformed
    or incomplete responses still consume reported usage and the attempt.
    No answer or grading data is returned to a model. Not durable live ledger.
    """
    def __init__(self,bundle,*,source=None):
        self.b=bundle
        self.source=own.OWN_SOURCE if source is None else source
        self.rows={a:{"status":"UNSENT","usage":None,"reserved_usd":str(
            estimated_cost(INPUT_CAP,OUTPUT_CAP))} for a in ORDER}
        self.halted=False
        self.ids=set()
        self.active=None
        self.next=0

    def admit(self,arm,count):
        need(not self.halted and self.active is None and self.next<len(ORDER)
             and arm==ORDER[self.next],"Illegal replay dispatch or retry")
        need(type(count) is int and 0<count<=INPUT_CAP,
             "Missing or over-cap simulated provider input count")
        self.rows[arm].update(status="DISPATCH_UNCONFIRMED",preflight_input_count=count)
        self.active=arm

    def unknown(self,arm):
        need(self.active==arm,"No matching dispatched arm")
        self.rows[arm]["status"]="UNKNOWN_USAGE_HOLD_FULL_RESERVE"
        self.halted=True
        self.active=None

    def receive(self,arm,response):
        need(self.active==arm,"No matching dispatched arm")
        row=self.rows[arm]
        # Usage reconciled BEFORE considering output validity or completion.
        try:
            need(type(response) is dict and response.get("model")==MODEL,
                 "Model snapshot mismatch")
            rid=response.get("id")
            need(type(rid) is str and re.fullmatch(r"resp_[A-Za-z0-9_-]{1,128}",rid)
                 and rid not in self.ids,"Invalid or reused response ID")
            self.ids.add(rid)
            usage=response["usage"]
            i,o,total=(usage[k] for k in ("input_tokens","output_tokens","total_tokens"))
            cached=usage["input_tokens_details"]["cached_tokens"]
            reasoning=usage["output_tokens_details"]["reasoning_tokens"]
            need(all(type(x) is int and x>=0 for x in (i,o,total,cached,reasoning))
                 and total==i+o and cached<=i and reasoning<=o,"Invalid usage")
            row["usage"]={"input_tokens":i,"output_tokens":o,"total_tokens":total,
                          "cached_tokens":cached,"reasoning_tokens":reasoning}
            row["response_id_sha256"]=digest(rid.encode())
            # No cached discount applied; this is a conservative standard
            # token estimate, never an invoice or cache-write accounting.
            row["estimated_standard_cost_usd"]=str(estimated_cost(i,o))
            need(i==row["preflight_input_count"] and i<=INPUT_CAP and o<=OUTPUT_CAP,
                 "Provider count mismatch or cap exceeded")
        except (ValueError,KeyError,TypeError):
            self.unknown(arm)
            return row
        self.active=None
        self.next+=1
        row["status"]="RESPONSE_REJECTED_USAGE_ACCOUNTED"
        if response.get("status")!="completed":
            row["status"]="INCOMPLETE_USAGE_ACCOUNTED"
            return row
        try:
            items=response["output"]
            need(type(items) is list,"Response output absent")
            messages=[]
            for item in items:
                need(type(item) is dict,"Invalid output item")
                if item.get("type")=="reasoning":continue
                need(item.get("type")=="message" and item.get("role")=="assistant"
                     and item.get("status")=="completed","Unexpected response item")
                messages.append(item)
            need(len(messages)==1,"One assistant message required")
            content=messages[0]["content"]
            need(type(content) is list and len(content)==1 and
                 content[0].get("type")=="output_text","Refusal or nontext response")
            text=content[0]["text"]
            need(type(text) is str,"Response text missing")
            raw=text.encode("utf8","strict")
            row["submission_bytes"]=len(raw)
            row["submission_sha256"]=digest(raw)
            final=apply_text_submission(arm,self.b.base(arm),raw)
            if arm=="I_NATIVE":
                preflight_generated_python(final)
            else:
                session=OfflineDeclarativeDocument(arm,self.source,source_sha=self.b.source_sha)
                need(session.base==self.b.base(arm),"Base mismatch")
                session.submit(raw)
            row["status"]="TEXT_VALIDATED_NATIVE_EXECUTION_NOT_AUTHORIZED"
            row["final_sha256"]=digest(final)
        except (ValueError,UnicodeError,TypeError,KeyError,AttributeError,RuntimeError):
            pass
        return row

    def report(self):
        # Simulated cost, never provider charge. Unknown held at full reserve
        # (or known overrun estimate, whichever is greater).
        held=Decimal("0");accounted=Decimal("0")
        for row in self.rows.values():
            amount=Decimal(row["reserved_usd"])
            observed=Decimal(row.get("estimated_standard_cost_usd","0"))
            if row["status"] in ("UNKNOWN_USAGE_HOLD_FULL_RESERVE","DISPATCH_UNCONFIRMED"):
                held+=max(amount,observed)
            elif row["status"]=="UNSENT":
                held+=amount
            else:accounted+=observed
        return {"rows":self.rows,"halted":self.halted,
                "simulated_reserved_usd":str(held),
                "simulated_accounted_standard_cost_usd":str(accounted),
                "actual_provider_charge_usd":None,"provider_calls":0,
                "model_launch_allowed":False,"native_execution_authorized":False}


def main():
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("--tokenizer-python",required=True)
    p.add_argument("--write-manifest",type=Path)
    p.add_argument("--check-manifest",type=Path)
    args=p.parse_args()
    m=make_manifest(args.tokenizer_python)
    raw=(json.dumps(m,sort_keys=True,indent=2)+"\n").encode()
    if args.write_manifest:
        with args.write_manifest.open("xb") as f:f.write(raw)
    if args.check_manifest:
        need(args.check_manifest.read_bytes()==raw,"Proposed manifest drift")
    print(raw.decode())
    print("MANIFEST_SHA256",digest(raw))

if __name__=="__main__":main()
