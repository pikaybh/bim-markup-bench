"""Prospective private native-attempt diagnostic recorder.

Trusted host-side caller must separately authorize and review exact script
bytes. This recorder is not an authorization policy, model tool, or grader.
Uses the unchanged pinned image/command/isolation and historical output cap.
"""
import json,os,re
from pathlib import Path
from tempfile import TemporaryDirectory
from src.runner import own_crud_isolated_worker as worker
from src.runner.generated_candidate import _recover_ifc,MAX_RESULT_BYTES,MAX_STDOUT_BYTES,MAX_STDERR_BYTES,candidate_content_sha256
from src.runner.one_shot_text_transport import digest,need
from src.imperative_control.tool_policy import preflight_generated_python
from tools.creation_guidance_isolated_controls import check_worker

POLICY="external-native-diagnostics-v1"
def durable(path,raw):
    with path.open("xb") as h:h.write(raw);h.flush();os.fsync(h.fileno())
    return digest(raw)
def write(path,obj):
    return durable(path,(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode())
def classify(events,trace,error):
    # Controller failures take precedence over candidate-controlled text.
    if "CLEANUP_STARTED" in events and "CLEANUP_CONFIRMED" not in events:
        return "CLEANUP_UNCONFIRMED"
    if "ATTACH_STARTED" not in events:return "WORKER_PRESTART_FAILED"
    if trace is None:return "ATTACH_CAPTURE_UNAVAILABLE"
    if trace["capture_exceeded"] or trace["capture_failed"]:return "WORKER_CAPTURE_FAILED"
    msg=str(error) if error else ""
    if "external wall clock limit" in msg:return "WORKER_TIMEOUT"
    if trace["returncode"]!=0:
        # stderr is untrusted. Retain evidence, not a definitive attribution
        # or a changed historical success/failure score.
        if "OWN trusted fixture IFC outside small return cap" in trace["stderr"].decode("utf8",errors="replace"):
            return "NONZERO_EXIT_EXPORT_CAP_REPORTED"
        return "ISOLATED_NONZERO_EXIT"
    if error:return "RESULT_EXPORT_REJECTED"
    return "NATIVE_OUTPUT_RECOVERED"

def run_reviewed_attempt(*,source,source_sha,script,reviewed_script_sha,attempt_dir):
    source=Path(source);attempt=Path(attempt_dir)
    need(source.is_file() and not source.is_symlink() and source_sha==digest(source.read_bytes()),"Source pin mismatch")
    need(candidate_content_sha256(script)==reviewed_script_sha,"Reviewed script hash mismatch")
    preflight_generated_python(script)
    # Claim is private and exclusive; never reuse a partially executed attempt.
    need(attempt.is_absolute() and attempt.parent.is_dir() and not attempt.parent.is_symlink() and not attempt.exists() and not attempt.is_symlink(),"Fresh private attempt directory required")
    attempt.mkdir()
    claim={"policy":POLICY,"source_sha256":source_sha,"reviewed_script_sha256":reviewed_script_sha,
        "image":worker.IMAGE_ID,"wall_seconds":15,"result_cap_bytes":MAX_RESULT_BYTES,
        "source_bytes":source.stat().st_size,"source_exceeds_result_cap":source.stat().st_size>MAX_RESULT_BYTES}
    claimsha=write(attempt/"claim.json",claim)
    trace=None;events=[];output=None;error=None;capture_info=None
    def record_event(event):
        events.append(event)
    def capture(value):
        nonlocal trace,capture_info
        need(trace is None,"Multiple attach captures")
        need(len(value["stdout"])<=MAX_STDOUT_BYTES and len(value["stderr"])<=MAX_STDERR_BYTES,"Capture cap exceeded")
        trace=value
        capture_info={k:v for k,v in value.items() if k not in ("stdout","stderr")}
        for key in ("stdout","stderr"):
            capture_info[key+"_sha256"]=durable(attempt/(key+".bin"),value[key])
            capture_info[key+"_bytes"]=len(value[key])
        write(attempt/"capture.json",capture_info)
    try:
        check_worker()
        with TemporaryDirectory(prefix="external-native-attempt-") as tmp:
            root=Path(tmp);inp=root/"input";task=root/"task";inp.mkdir();task.mkdir()
            src=inp/"input.ifc";code=task/"solution.py"
            src.write_bytes(source.read_bytes());code.write_bytes(script)
            need(digest(src.read_bytes())==source_sha and digest(code.read_bytes())==reviewed_script_sha,"Staging drift")
            raw=worker.isolated_run(["/opt/ifc_worker/run_candidate.py"],{"/input":inp,"/task":task},
                candidate=True,wall_seconds=15,capture=capture,events=record_event)
            need("CLEANUP_CONFIRMED" in events,"Worker cleanup not verified")
            output=_recover_ifc(raw)
            need(digest(src.read_bytes())==source_sha and digest(code.read_bytes())==reviewed_script_sha,"Mounted input drift")
    except (ValueError,RuntimeError,OSError) as ex:
        error=ex;output=None
        write(attempt/"private_error.json",{"type":type(ex).__name__,"message":str(ex)})
    need(digest(source.read_bytes())==source_sha,"Original input changed")
    category=classify(events,trace,error)
    result={"status":category,"claim_sha256":claimsha,"events":events,"capture":capture_info,
        "controller_exception_type":type(error).__name__ if error else None,
        "result_sha256":None,"native_scoring_performed":False,"provider_calls":0,
        "historical_scores_changed":False,"stderr_untrusted":True}
    if output is not None:
        need(category=="NATIVE_OUTPUT_RECOVERED","Unexpected export status")
        result["result_sha256"]=durable(attempt/"result.ifc",output)
    write(attempt/"attempt.json",result)
    return result
