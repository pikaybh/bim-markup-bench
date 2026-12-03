"""Prospective offline one-shot text transport; NOT a live model runner.

Line edits modify literal document text, never BIM objects or native commands.
The entire serialized UTF-8 submission envelope counts toward the common cap,
including coordinates, hashes, JSON escaping and filenames. No execution or
provider access is authorized. Old frozen experiment configurations unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re
import time

MAX_SUBMISSION_BYTES=32768
MAX_DOCUMENT_BYTES=2_000_000
MAX_HUNKS=512
MAX_LINES=100_000
MAX_WALL_SECONDS=180
FILES={"D_FULL":"building.xml","D_MANAGED":"building.xml","I_NATIVE":"solution.py"}


class TextSubmissionBlocked(ValueError):
    pass


def need(ok,why):
    if not ok:
        raise TextSubmissionBlocked(why)


def digest(raw):
    return sha256(raw).hexdigest()


def _lines(raw):
    need(type(raw) is bytes and len(raw)<=MAX_DOCUMENT_BYTES,
         "Document exceeds byte ceiling")
    try:
        text=raw.decode("utf8","strict")
    except UnicodeError as exc:
        raise TextSubmissionBlocked("Document must be UTF-8") from exc
    need("\r" not in text and "\x00" not in text and not text.startswith("\ufeff"),
         "Only LF UTF-8 documents")
    # LF, not str.splitlines: Unicode separators are ordinary characters.
    parts=text.split("\n")
    lines=[s+"\n" for s in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    need(len(lines)<=MAX_LINES,"Document exceeds line ceiling")
    return lines


def _pairs(items):
    result={}
    for k,v in items:
        need(k not in result,"Duplicate JSON field")
        result[k]=v
    return result


def _integer(s):
    need(len(s)<=8,"Integer outside transport bounds")
    return int(s)


def _constant(_):
    raise TextSubmissionBlocked("Invalid JSON numeric value")


def decode_envelope(raw):
    need(type(raw) is bytes and 0<len(raw)<=MAX_SUBMISSION_BYTES,
         "Entire UTF-8 submission exceeds byte ceiling")
    try:
        obj=json.loads(raw.decode("utf8","strict"),object_pairs_hook=_pairs,
                       parse_int=_integer,parse_constant=_constant)
    except (ValueError,UnicodeError,RecursionError) as exc:
        raise TextSubmissionBlocked("Invalid bounded JSON submission") from exc
    need(type(obj) is dict and set(obj)=={"filename","base_sha256","edits"},
         "Unexpected submission fields")
    need(type(obj["filename"]) is str and
         type(obj["base_sha256"]) is str and
         re.fullmatch(r"[0-9a-f]{64}",obj["base_sha256"]) is not None,
         "Invalid file identity")
    edits=obj["edits"]
    need(type(edits) is list and 1<=len(edits)<=MAX_HUNKS,
         "Bounded nonempty edit list required")
    for e in edits:
        need(type(e) is dict and set(e)=={"start","end","text"},
             "Only literal line replacements allowed")
        need(type(e["start"]) is int and type(e["end"]) is int and
             type(e["text"]) is str,"Invalid line replacement types")
        try:
            _lines(e["text"].encode("utf8","strict"))
        except UnicodeError as exc:
            raise TextSubmissionBlocked("Invalid replacement Unicode") from exc
    return obj


def apply_text_submission(arm,base,raw):
    """Apply all zero-based half-open spans to the SAME immutable base.

    Ordered, nonoverlapping spans; adjacent allowed except repeated start.
    Each replacement is literal UTF-8 text. Internal blank lines preserved.
    No patch application depends on success of another hunk. No file IO.
    """
    need(arm in FILES,"Unknown arm")
    if arm=="I_NATIVE":
        need(base==b"","Python authoring starts from empty solution.py")
    lines=_lines(base)
    obj=decode_envelope(raw)
    need(obj["filename"]==FILES[arm] and obj["base_sha256"]==digest(base),
         "Wrong filename or stale base")
    prev_end=0
    prev_start=-1
    pieces=[]
    for e in obj["edits"]:
        a,b=e["start"],e["end"]
        need(prev_end<=a<=b<=len(lines) and a>prev_start,
             "Overlapping, unordered or out-of-range line spans")
        need(a!=b or e["text"]!="","Empty insertion")
        pieces.extend(lines[prev_end:a])
        pieces.append(e["text"])
        prev_end=b
        prev_start=a
    pieces.extend(lines[prev_end:])
    candidate="".join(pieces).encode("utf8")
    _lines(candidate)
    need(candidate and candidate!=base,"Empty or unchanged final document")
    return candidate


@dataclass(frozen=True)
class AcceptedText:
    arm:str
    base_sha256:str
    submission_sha256:str
    final_sha256:str
    submission_bytes:int
    initial_document_bytes:int
    final_document_bytes:int
    final_bytes:bytes
    elapsed_ms:int

    def receipt(self):
        return {k:v for k,v in self.__dict__.items() if k!="final_bytes"} | {
            "status":"OFFLINE_TEXT_ACCEPTED","attempts":1,"feedback_rounds":0,
            "provider_calls":0,"actual_input_tokens":None,"actual_output_tokens":None,
            "model_launch_allowed":False,"native_execution_authorized":False,
        }


class OneShotTextSession:
    """One attempt, including rejection. No diagnostics fed to a model."""
    def __init__(self,arm,base,validate_final):
        need(arm in FILES and callable(validate_final),"Invalid host session")
        _lines(base)
        self._arm=arm
        self._base=base
        self._validate=validate_final
        self._started=time.monotonic()
        self._attempted=False
        self._accepted=None

    def check_deadline(self):
        need(time.monotonic()-self._started<=MAX_WALL_SECONDS,"Deadline exceeded")

    def submit(self,raw):
        need(not self._attempted,"One-shot submission already consumed")
        self._attempted=True
        self.check_deadline()
        result=apply_text_submission(self._arm,self._base,raw)
        self._validate(result)
        self.check_deadline()
        self._accepted=AcceptedText(
            self._arm,digest(self._base),digest(raw),digest(result),
            len(raw),len(self._base),len(result),result,
            int((time.monotonic()-self._started)*1000))
        return self._accepted
