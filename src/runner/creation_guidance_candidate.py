"""Prospective prompt-only intervention, never dispatches a request.

The old packet, schema, compiler, evaluator and collection receipts remain
unchanged. The new shared reference note is identical for every arm.
"""
from pathlib import Path
import json
from src.runner import own_pilot_protocol_candidate as old
from src.runner.matched_source_access_candidate import render
from src.runner.one_shot_text_transport import need,digest

ROOT=Path(__file__).resolve().parents[2]
GUIDE=ROOT/"spec/creation_identity_clarification_v1.md"
VERSION="OWN-CREATION-IDENTITY-GUIDANCE-V1"

def request(bundle,arm):
    r=old.request(bundle,arm)
    packet=json.loads(r["input"])
    raw=GUIDE.read_bytes()
    need(0<len(raw)<=8192,"Guidance size")
    note=raw.decode("utf8","strict")
    shared=packet["shared"]
    need("creation_identity_clarification.md" not in shared["source_text"],"Duplicate note")
    shared["source_text"]["creation_identity_clarification.md"]=note
    shared["source_catalog"].append({"filename":"creation_identity_clarification.md",
        "sha256":digest(raw),"utf8_bytes":len(raw),"line_count":len(note.splitlines())})
    # Correct count of files without changing old task or treatment.
    need(shared["guidance"].startswith("All five"),"Old guidance drift")
    shared["guidance"]=shared["guidance"].replace("All five","All six",1)
    shared["guidance"]+=" The creation_identity_clarification.md note takes precedence over earlier wording about identity or lifted fields; use only the rules for your editable representation."
    r["input"]=render(packet)
    return r
