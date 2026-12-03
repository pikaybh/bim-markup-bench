"""Prospective compact shared catalog and batched literal retrieval.

No source semantics or task interpretation in the server. The full old
guidance/spec and Python notes remain available as common immutable files.
Different rendered request from the historical candidate: no live approval.
"""
from __future__ import annotations

import json
import re
from types import MappingProxyType

from src.runner.literal_source_search_candidate import (
    SearchableSourceBundle, MAX_QUERIES, MAX_TERMS, MAX_TERM_BYTES, MAX_HITS,
)
from src.runner.matched_source_access_candidate import (
    OfflineReadTranscript, SourceText, _source_lines, MAX_READS, MAX_READ_BYTES,
    INPUT_CAP, SOURCE_NAMES, render, COMMON_GUIDANCE,
)
from src.runner.one_shot_text_transport import (
    need, digest, TextSubmissionBlocked, _pairs, _integer, _constant,
)

REFERENCE_NAMES=("language.md","python.md")
ALL_NAMES=SOURCE_NAMES+REFERENCE_NAMES
MAX_RANGES=8
GUIDANCE=(
    "All catalog files are immutable and shared. full.xml is native graph v3; "
    "managed.xml is source-backed; input.ifc is original STEP. language.md and "
    "python.md contain the complete prior reference notes; read as needed. "
    "Full graph uses #id references, s: strings, JSON arrays, exact schema, "
    "native-unit/local-frame extrusionDepth/localOrigin. Submit literal "
    "building.xml or solution.py edits once as JSON filename,base_sha256,edits "
    "with start,end,text (zero-based half-open LF line spans of initial target). "
    "Read/search batch: {\"queries\":[{\"filename\":\"full.xml\",\"terms\":[\"literal\"],"
    "\"start\":0,\"limit\":16,\"mode\":\"literal\"}],\"ranges\":[{\"filename\":\"managed.xml\","
    "\"start\":0,\"end\":20}]}. Either array may be empty; at least one request. "
    "Mode token uses exact ASCII alphanumeric/_/$ boundaries, case-sensitive; "
    "literal uses substring. OR terms; original line order, explicit next_start. "
    "6 queries,32 terms/query,64 hits/query,8 ranges,256 lines/range,32768 response "
    "UTF-8 bytes,32 read/search calls. No truncation, target hints, mutation API, "
    "repair, or evaluation feedback. Full prior history charged on every request."
)


class CompactSourceBundle(SearchableSourceBundle):
    def __init__(self,source,public,*,source_sha):
        super().__init__(source,public,source_sha=source_sha)
        # Preserve exact prior reference text, including original common and
        # search guidance. Expose both reference files to ALL arms.
        previous=super().shared()
        refs={"language.md":self.managed_spec+"\n\n"+previous["common_guidance"]
              +"\n\n"+previous["source_access_guidance"],
              "python.md":self.native_notes}
        files=dict(self.files)
        for name,text in refs.items():
            raw=text.encode("utf8")
            files[name]=SourceText(name,raw,_source_lines(raw))
        self.files=MappingProxyType(files)

    def shared(self):
        return {"task":dict(self.public),"source_sha256":self.source_sha,
                "source_catalog":[self.files[n].metadata() for n in ALL_NAMES],
                "guidance":GUIDANCE}

    def arm_contract(self,arm):
        result=super().arm_contract(arm)
        result.pop("native_api_notes")
        return result

    def _token_search(self,q):
        need(type(q) is dict and set(q)=={"filename","terms","start","limit","mode"},
             "Invalid token query")
        name,terms,start,limit,mode=(q[k] for k in ("filename","terms","start","limit","mode"))
        need(type(name) is str and name in self.files,"Unknown source file")
        need(type(mode) is str and mode in ("literal","token"),"Unknown search mode")
        need(type(terms) is list and 1<=len(terms)<=MAX_TERMS,"Invalid terms")
        for term in terms:
            need(type(term) is str and term.strip() and
                 len(term.encode("utf8","strict"))<=MAX_TERM_BYTES and
                 all(ord(c)>=32 and c!="\x7f" for c in term),"Invalid term")
        need(len(set(terms))==len(terms),"Duplicate terms")
        doc=self.files[name]
        need(type(start) is int and 0<=start<=len(doc.lines) and
             type(limit) is int and 1<=limit<=MAX_HITS,"Invalid cursor/limit")
        # Generic lexical boundaries; no IFC parse or entity traversal.
        if mode=="token":
            pattern=re.compile(r"(?<![A-Za-z0-9_$])(?:"+ "|".join(map(re.escape,terms))
                               +r")(?![A-Za-z0-9_$])")
            match=lambda line:pattern.search(line) is not None
        else:
            match=lambda line:any(t in line for t in terms)
        hits=[]
        count=0
        for i in range(start,len(doc.lines)):
            if match(doc.lines[i]):
                count+=1
                if len(hits)<limit:hits.append({"line":i,"text":doc.lines[i]})
        return {"filename":name,"sha256":digest(doc.raw),"start":start,
                "matching_lines_from_start":count,"hits":hits,
                "next_start":hits[-1]["line"]+1 if count>len(hits) else None}

    def batch(self,action):
        need(type(action) is dict and set(action)=={"queries","ranges"},"Invalid batch")
        queries,ranges=action["queries"],action["ranges"]
        need(type(queries) is list and len(queries)<=MAX_QUERIES and
             type(ranges) is list and len(ranges)<=MAX_RANGES and
             (queries or ranges),"Invalid batch sizes")
        result={"results":[self._token_search(q) for q in queries],"ranges":[]}
        for q in ranges:
            need(type(q) is dict and set(q)=={"filename","start","end"},"Invalid range")
            result["ranges"].append(self.read(**q))
        need(len(render(result).encode("utf8"))<=MAX_READ_BYTES,
             "Combined response exceeds byte ceiling")
        return result


class CompactReadTranscript(OfflineReadTranscript):
    def read(self,raw):
        need(self._started and not self._done and not self._failed,"Transcript inactive")
        try:
            text=self._charge_output(raw)
            action=json.loads(text,object_pairs_hook=_pairs,parse_int=_integer,
                              parse_constant=_constant)
            need(self._reads<MAX_READS,"Read/search limit")
            reply=self.bundle.batch(action)
            history=self._history+[{"model_read_request":text,"source_read_response":reply}]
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
            raise TextSubmissionBlocked("Compact read blocked: "+str(exc)) from exc
