"""Prospective source-only common observation/access contract, offline only.

The three arms share the exact source bytes and both XML observations. The
editable target and authoring guidance are the treatment. A static one-shot
prompt is measured as a complete rendered text; optional read-before-submit
transcript simulation is a NEW protocol candidate, not approval of extra
model calls under the old one-shot design.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from types import MappingProxyType

from src.direct_markup.document_edit_candidate import editable_document
from src.imperative_control.agent_runner import API_NOTES
from src.direct_markup.agent_runner import LANGUAGE_SPEC
from src.runner.one_shot_text_transport import (
    FILES, MAX_SUBMISSION_BYTES, apply_text_submission,
    digest, need, TextSubmissionBlocked,
)
from src.runtime import standalone_object_graph as full
from src.runtime import managed_projected_state as managed
from src.runtime.ifc_snapshot import snapshot_source
from src.security.agent_boundary import validate_agent_payload

INPUT_CAP=20_000
OUTPUT_CAP=6_000
MAX_SOURCE_BYTES=2_000_000
MAX_READS=32
MAX_READ_LINES=256
MAX_READ_BYTES=32_768
SOURCE_NAMES=("full.xml","managed.xml","input.ifc")
COMMON_GUIDANCE=(
    "Source files are immutable and shared by all arms. full.xml is the complete "
    "native IFC graph v3: Objects and Resources, exact schema and integer entity IDs; "
    "references use #id, text s:, arrays use JSON, optional nulls are omitted. "
    "Object extrusionDepth and localOrigin are native-unit local-frame parameters; "
    "resources retain all residual entities. managed.xml is the source-backed "
    "ManagedState with Elements and Relations, anchored to the source projection. "
    "input.ifc is the original native STEP text. Use only the public task and source. "
    "For text submission, JSON filename, base_sha256, edits; each edit has start, "
    "end and literal text. Indices are zero-based half-open LF lines of the initial "
    "editable file, sorted nonoverlapping. One submission, no evaluation feedback. "
    "No implicit geometry/command operations are provided by this text interface."
)
AUTHORING={
    "D_FULL":"Edit building.xml (initial bytes exactly full.xml) as complete declarative state.",
    "D_MANAGED":"Edit building.xml (initial bytes exactly managed.xml) as managed declarative state.",
    "I_NATIVE":"Author solution.py from an empty file; native IFC Python code, preflight only in this offline harness.",
}


def render(value):
    """Exact local reference text, NOT a provider request/chat template."""
    return json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,
                      allow_nan=False)


def _source_lines(raw):
    need(type(raw) is bytes and 0<len(raw)<=MAX_SOURCE_BYTES,"Source text exceeds bounded access")
    try:
        txt=raw.decode("utf8","strict")
    except UnicodeError as exc:
        raise TextSubmissionBlocked("Source text must be UTF-8") from exc
    need("\x00" not in txt,"Binary source not supported by text access")
    parts=txt.split("\n")
    return tuple([s+"\n" for s in parts[:-1]]+([parts[-1]] if parts[-1] else []))


@dataclass(frozen=True)
class SourceText:
    name:str
    raw:bytes
    lines:tuple[str,...]

    def metadata(self):
        return {"filename":self.name,"sha256":digest(self.raw),
                "utf8_bytes":len(self.raw),"line_count":len(self.lines)}


class MatchedSourceBundle:
    """Construct from host-selected source and sanitized public payload only."""
    def __init__(self,source:Path,public:dict,*,source_sha):
        self.public=MappingProxyType(validate_agent_payload(public))
        source=Path(source)
        need(source.is_file() and not source.is_symlink(),"Regular source required")
        need(source.stat().st_size<=MAX_SOURCE_BYTES,"Source too large for candidate text access")
        native=source.read_bytes()
        need(digest(native)==source_sha,"Source SHA mismatch")
        self.source_sha=source_sha
        docs={
            "full.xml":editable_document("D_FULL",full.export_object_source(source)),
            "managed.xml":editable_document("D_MANAGED",
                          managed.project_managed_state(source,source_sha=source_sha)),
            "input.ifc":native,
        }
        need(snapshot_source(source).source_sha256==source_sha,"Source changed during observation")
        self.files=MappingProxyType({n:SourceText(n,raw,_source_lines(raw))
                                     for n,raw in docs.items()})
        self.managed_spec=LANGUAGE_SPEC.read_text(encoding="utf8")
        self.native_notes=API_NOTES.read_text(encoding="utf8")

    def shared(self):
        return {"task":dict(self.public),"source_sha256":self.source_sha,
                "source_catalog":[self.files[n].metadata() for n in SOURCE_NAMES],
                "common_guidance":COMMON_GUIDANCE,"managed_language_spec":self.managed_spec}

    def base(self,arm):
        need(arm in FILES,"Unknown arm")
        if arm=="I_NATIVE":return b""
        return self.files["full.xml" if arm=="D_FULL" else "managed.xml"].raw

    def arm_contract(self,arm):
        base=self.base(arm)
        return {"arm":arm,"authoring":AUTHORING[arm],"filename":FILES[arm],
                "base_sha256":digest(base),"line_index_base":0,
                "native_api_notes":self.native_notes if arm=="I_NATIVE" else ""}

    def request(self,arm,*,complete=False,history=()):
        common=self.shared()
        if complete:
            common["source_text"]={n:self.files[n].raw.decode("utf8") for n in SOURCE_NAMES}
        return render({"shared":common,"treatment":self.arm_contract(arm),
                       "history":list(history)})

    def read(self,filename,start,end):
        """Read-only literal lines; no path resolution or IFC query API."""
        need(type(filename) is str and filename in self.files,"Unknown source file")
        doc=self.files[filename]
        need(type(start) is int and type(end) is int and
             0<=start<end<=len(doc.lines) and end-start<=MAX_READ_LINES,
             "Invalid bounded source range")
        text="".join(doc.lines[start:end])
        need(len(text.encode("utf8"))<=MAX_READ_BYTES,"Source range exceeds byte bound")
        return {"filename":filename,"sha256":digest(doc.raw),
                "start":start,"end":end,"text":text}


def measure_static(bundle,arm,count):
    """Exact local reference tokenizer count on complete serialized text.

    Count must be a trusted host implementation; never a model-supplied number.
    Passing is reference-only, never provider admission.
    """
    raw=bundle.request(arm,complete=True)
    n=count(raw)
    need(type(n) is int and n>=0,"Invalid reference count")
    return {"arm":arm,"request_sha256":digest(raw.encode("utf8")),
            "request_utf8_bytes":len(raw.encode("utf8")),"reference_input_tokens":n,
            "reference_input_cap_pass":n<=INPUT_CAP,
            "actual_provider_input_tokens":None,"model_launch_allowed":False}


class OfflineReadTranscript:
    """Prospective multi-read simulation with cumulative full-request counting.

    No live model. Charges repeated history in EVERY subsequent rendered request,
    and charges the full literal model-authored JSON read/submit responses.
    If the next full request cannot fit, do not expose the read result.
    The old one-shot protocol has NOT authorized these extra requests.
    """
    def __init__(self,bundle,arm,count):
        need(arm in FILES and callable(count),"Invalid transcript contract")
        self.bundle=bundle
        self.arm=arm
        self.count=count
        self._history=[]
        self._inputs=0
        self._outputs=0
        self._reads=0
        self._output_bytes=0
        self._unmeasurable_output=False
        self._input_counts=[]
        self._output_counts=[]
        self._started=False
        self._done=False
        self._failed=False

    def _n(self,text):
        n=self.count(text)
        need(type(n) is int and n>=0,"Invalid reference token count")
        return n

    def start(self):
        need(not self._started and not self._failed,"Transcript already started")
        self._started=True
        try:
            request=self.bundle.request(self.arm)
            n=self._n(request)
            need(n<=INPUT_CAP,"Reference input cap exceeded")
            self._inputs=n
            self._input_counts.append(n)
            return request
        except Exception:
            self._failed=True
            raise

    def _charge_output(self,raw):
        # A rejected model response still consumes output budget. Do not
        # charge a blocked next input that was never made available.
        if type(raw) is not bytes:
            self._unmeasurable_output=True
            raise TextSubmissionBlocked("Model response must be bytes")
        self._output_bytes+=len(raw)
        if not 0<len(raw)<=MAX_SUBMISSION_BYTES:
            self._unmeasurable_output=True
            raise TextSubmissionBlocked("Response outside bounded UTF-8 accounting")
        try:
            text=raw.decode("utf8","strict")
        except UnicodeError:
            self._unmeasurable_output=True
            raise
        n=self._n(text)
        self._outputs+=n
        self._output_counts.append(n)
        need(self._outputs<=OUTPUT_CAP,"Cumulative reference output cap exceeded")
        return text

    def read(self,raw):
        need(self._started and not self._done and not self._failed,"Transcript inactive")
        try:
            text=self._charge_output(raw)
            from src.runner.one_shot_text_transport import _pairs,_integer,_constant
            action=json.loads(text,object_pairs_hook=_pairs,
                              parse_int=_integer,parse_constant=_constant)
            need(type(action) is dict and set(action)=={"filename","start","end"},
                 "Only source text range reads")
            need(self._reads<MAX_READS,"Read-count cap exceeded")
            reply=self.bundle.read(**action)
            history=self._history+[{"model_read_request":text,
                                    "source_read_response":reply}]
            request=self.bundle.request(self.arm,history=history)
            n=self._n(request)
            need(self._inputs+n<=INPUT_CAP,"Cumulative reference input cap exceeded")
            self._inputs+=n
            self._input_counts.append(n)
            self._reads+=1
            self._history=history
            return request
        except (ValueError,UnicodeError,RecursionError,TypeError) as exc:
            self._failed=True
            raise TextSubmissionBlocked("Offline source read blocked: "+str(exc)) from exc

    def submit(self,raw):
        need(self._started and not self._done and not self._failed,"Transcript inactive")
        self._done=True
        try:
            self._charge_output(raw)
            return apply_text_submission(self.arm,self.bundle.base(self.arm),raw)
        except Exception:
            self._failed=True
            raise

    def receipt(self):
        return {"reference_input_tokens":self._inputs,"reference_output_tokens":self._outputs,
                "reference_input_request_counts":list(self._input_counts),
                "reference_output_response_counts":list(self._output_counts),
                "attempted_response_utf8_bytes":self._output_bytes,
                "unmeasurable_output":self._unmeasurable_output,
                "source_reads":self._reads,"failed":self._failed,
                "text_submission_finished":self._done and not self._failed,
                "final_document_validated":False,
                "provider_calls":0,"actual_provider_tokens":None,
                "native_execution_authorized":False,"model_launch_allowed":False,
                "protocol_registered":False}
