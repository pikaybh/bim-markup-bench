"""Prospective generic exact-text replacement transport. Offline only.
No BIM commands, XML parsing, automatic correction, IO or model calls.
Host binds immutable target bytes and hash; model authors literal text.
"""
import json
from src.runner.one_shot_text_transport import (
    FILES,MAX_HUNKS,MAX_SUBMISSION_BYTES,MAX_DOCUMENT_BYTES,
    need,digest,_lines,_pairs,_integer,_constant,apply_text_submission,
)

VERSION="EXACT_TEXT_REPLACEMENT_V1"

def apply(arm,base,raw,*,expected_base_sha):
    need(arm in FILES and digest(base)==expected_base_sha,"Wrong host-bound base")
    _lines(base)
    need(arm!="I_NATIVE" or base==b"","Python target must start empty")
    need(type(raw) is bytes and 0<len(raw)<=MAX_SUBMISSION_BYTES,"Submission size")
    obj=json.loads(raw.decode("utf8","strict"),object_pairs_hook=_pairs,
                   parse_int=_integer,parse_constant=_constant)
    need(type(obj) is dict and set(obj)=={"filename","base_sha256","edits"},"Unexpected fields")
    need(obj["filename"]==FILES[arm] and obj["base_sha256"]==expected_base_sha,"Wrong filename or stale base")
    edits=obj["edits"]
    need(type(edits) is list and 1<=len(edits)<=MAX_HUNKS,"Invalid edit list")
    text=base.decode("utf8")
    spans=[]
    for h in edits:
        need(type(h) is dict and set(h)=={"old","new"} and
             all(type(h[k]) is str for k in h),"Only exact literal replacements")
        old,new=h["old"],h["new"]
        _lines(old.encode("utf8","strict"));_lines(new.encode("utf8","strict"))
        need(old!=new,"No-op edit")
        if not old:
            need(not text and len(edits)==1,"Empty anchor only for empty document")
            start=0
        else:
            start=text.find(old)
            need(start>=0 and text.find(old,start+1)<0,"Missing or ambiguous original anchor")
        spans.append((start,start+len(old),new))
    spans.sort(key=lambda h:h[0])
    cursor=0;previous=-1;pieces=[]
    for start,end,new in spans:
        need(start>=cursor and start>previous,"Overlapping anchors")
        pieces.extend((text[cursor:start],new));cursor=end;previous=start
    pieces.append(text[cursor:])
    result="".join(pieces).encode("utf8")
    _lines(result)
    need(result and result!=base,"Empty or unchanged document")
    return result

def envelope_for_control(arm,base,final):
    """Developer control only. Not available to the experimental model."""
    import difflib
    a=_lines(base);b=_lines(final)
    edits=[]
    for op,i,j,k,l in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes():
        if op=="equal":continue
        old="".join(a[i:j]);new="".join(b[k:l])
        # Literal context for insertions. Ambiguous or overlapping anchors
        # are rejected; the control helper never guesses or repairs.
        if not old and a:
            if i<len(a):old=a[i];new+=old
            else:old=a[i-1];new=old+new
        edits.append({"old":old,"new":new})
    obj={"filename":FILES[arm],"base_sha256":digest(base),"edits":edits}
    raw=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
    # No fallback or repair: developer controls must produce exact bytes.
    need(apply(arm,base,raw,expected_base_sha=digest(base))==final,"Developer control mismatch")
    return raw
