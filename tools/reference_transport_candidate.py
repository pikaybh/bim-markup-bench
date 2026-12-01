"""Offline prompt-only factorial candidate; no collection or execution.
All conditions receive identical source bytes and reference files within
the reference factor. The transport factor changes only generic edit syntax.
"""
from pathlib import Path
import json
from src.runner import own_pilot_protocol_candidate as old
from src.runner import own_common_runner as own
from src.runner import creation_guidance_candidate as guide
from src.direct_markup.agent_runner import LANGUAGE_SPEC
from src.imperative_control.agent_runner import API_NOTES
from src.runner.one_shot_text_transport import need,digest
from src.runner.matched_source_access_candidate import _source_lines

ROOT=own.ROOT
REFERENCES={"language.md":ROOT/"spec/own_graph_authoring_reference_v2.md",
            "python.md":ROOT/"spec/own_python_authoring_reference_v2.md"}
PINS={"language.md":"dc1381e179d14734604b3e9b30ced98be91e09ee4d5c47fe99cc98c50e1e539c",
      "python.md":"3c6de73c6c2d2c2d2cebd244c282b606ccf33b397a522defe5c82acd481d968d"}
DOCS=("legacy","current")
TRANSPORTS=("line","exact")
CELLS=tuple(d+"/"+t+"/"+a for d in DOCS for t in TRANSPORTS for a in own.ARMS)
COMMON=("All six source/reference texts are provided in full and immutable. "
        "The editable file is designated in treatment; use only its representation. "
        "No source tool calls. Submit exactly one literal JSON file-edit envelope. "
        "No BIM authoring API for XML, no repair or feedback. "
        "The transport contract below governs submission syntax. "
        "The creation identity note governs identity and lifted fields.")
SYNTAX={
    "line":("Submit filename,base_sha256,edits with start,end,text (zero-based "
            "half-open LF line spans of the initial editable file), sorted "
            "nonoverlapping. Empty Python target has line range [0,0)."),
    "exact":("Submit filename,base_sha256,edits with old,new literal strings. "
             "Each old string must occur exactly once in the initial editable "
             "file. Resolve all anchors against the original file; no overlaps. "
             "To insert, replace a unique surrounding string with the desired "
             "text including that unchanged string. To delete, use empty new. "
             "Empty old is allowed only for one edit of the initially empty "
             "Python file. Do not supply numeric positions.")
}

def references(doc):
    need(doc in DOCS,"Unknown reference factor")
    if doc=="legacy":
        refs={"language.md":LANGUAGE_SPEC.read_text(encoding="utf8").encode("utf8"),"python.md":API_NOTES.read_text(encoding="utf8").encode("utf8")}
    else:
        refs={k:p.read_bytes() for k,p in REFERENCES.items()}
        need(all(digest(v)==PINS[k] for k,v in refs.items()),"Current reference drift")
    refs["creation_identity_clarification.md"]=guide.GUIDE.read_bytes()
    return refs

def request(bundle,arm,doc,transport):
    need(arm in own.ARMS and doc in DOCS and transport in TRANSPORTS,"Unknown factorial cell")
    r=old.request(bundle,arm)
    p=json.loads(r["input"])
    shared=p["shared"]
    # Legacy grammar and API note preserved verbatim. Drop inherited transport
    # and read/search appendices in BOTH reference conditions, replacing them
    # with the single explicit prospective transport contract.
    for name,raw in references(doc).items():
        shared["source_text"][name]=raw.decode("utf8","strict")
    shared["source_catalog"]=[{"filename":name,"sha256":digest(txt.encode("utf8")),
        "utf8_bytes":len(txt.encode("utf8")),"line_count":len(_source_lines(txt.encode("utf8")))}
        for name,txt in shared["source_text"].items()]
    shared["guidance"]=COMMON
    shared["transport_contract"]=SYNTAX[transport]
    p["treatment"].pop("line_index_base",None)
    r["input"]=old.render(p)
    return r
