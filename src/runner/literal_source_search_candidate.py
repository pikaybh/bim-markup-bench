"""Prospective literal source search, shared by every authoring arm.

No model-facing IFC query, traversal, task parsing, semantic ranking, target
selection or answer lookup. The caller supplies literal terms and cursors.
Search returns original lines, their coordinates, and explicit pagination.
"""
from __future__ import annotations

import json

from src.runner.matched_source_access_candidate import (
    MatchedSourceBundle, OfflineReadTranscript, MAX_READS, MAX_READ_BYTES,
    INPUT_CAP, render,
)
from src.runner.one_shot_text_transport import (
    TextSubmissionBlocked, need, digest, _pairs, _integer, _constant,
)

MAX_QUERIES=6
MAX_TERMS=32
MAX_TERM_BYTES=128
MAX_HITS=64
SEARCH_GUIDANCE=(
    "Read-only source access candidate: submit either a range object "
    '{"filename":"full.xml","start":0,"end":32} or a batch '
    '{"queries":[{"filename":"full.xml","terms":["literal"],"start":0,"limit":16}]}. '
    "Search is case-sensitive literal OR matching per line, in original order, "
    "not regex or a BIM query. Each result provides exact zero-based line indices, "
    "literal lines, match count from start and next_start (null when exhausted). "
    "At most 6 queries per batch, 32 terms per query, 64 hits per query, "
    "32768 UTF-8 response bytes in total. Read/search share the same 32-call "
    "limit. No automatic task-specific retrieval, no repair or evaluation feedback. "
    "Every subsequent request includes the entire prior history; cumulative "
    "input/output token accounting applies. Submit final file text once."
)


class SearchableSourceBundle(MatchedSourceBundle):
    def shared(self):
        return super().shared() | {"source_access_guidance":SEARCH_GUIDANCE}

    def search(self,queries):
        need(type(queries) is list and 1<=len(queries)<=MAX_QUERIES,
             "Bounded nonempty search batch required")
        results=[]
        for query in queries:
            need(type(query) is dict and set(query)=={"filename","terms","start","limit"},
                 "Unexpected literal search fields")
            filename,terms,start,limit=(query[k] for k in ("filename","terms","start","limit"))
            need(type(filename) is str and filename in self.files,"Unknown source file")
            need(type(terms) is list and 1<=len(terms)<=MAX_TERMS,
                 "Bounded literal terms required")
            for term in terms:
                need(type(term) is str and term.strip() and
                     len(term.encode("utf8","strict"))<=MAX_TERM_BYTES and
                     all(ord(c)>=32 and c!="\x7f" for c in term),
                     "Invalid literal search term")
            need(len(set(terms))==len(terms),"Duplicate literal terms")
            doc=self.files[filename]
            need(type(start) is int and 0<=start<=len(doc.lines) and
                 type(limit) is int and 1<=limit<=MAX_HITS,
                 "Invalid search cursor or page size")
            # Stable order, not relevance ranking. Match count includes only
            # the suffix starting at the supplied cursor, and no hidden filter.
            hits=[]
            count=0
            for i in range(start,len(doc.lines)):
                line=doc.lines[i]
                if any(t in line for t in terms):
                    count+=1
                    if len(hits)<limit:
                        hits.append({"line":i,"text":line})
            results.append({"filename":filename,"sha256":digest(doc.raw),
                            "start":start,"matching_lines_from_start":count,
                            "hits":hits,"next_start":hits[-1]["line"]+1
                            if count>len(hits) else None})
        reply={"results":results}
        need(len(render(reply).encode("utf8"))<=MAX_READ_BYTES,
             "Search response exceeds byte ceiling; request a smaller page")
        return reply


class OfflineSearchTranscript(OfflineReadTranscript):
    """New candidate, not an approved extension of the original one-shot plan."""
    def read(self,raw):
        need(self._started and not self._done and not self._failed,"Transcript inactive")
        try:
            text=self._charge_output(raw)
            action=json.loads(text,object_pairs_hook=_pairs,
                              parse_int=_integer,parse_constant=_constant)
            need(type(action) is dict,"Expected source access object")
            need(self._reads<MAX_READS,"Read/search-call cap exceeded")
            if set(action)=={"queries"}:
                reply=self.bundle.search(action["queries"])
            elif set(action)=={"filename","start","end"}:
                reply=self.bundle.read(**action)
            else:
                raise TextSubmissionBlocked("Only literal range or search batch")
            # Same exact renderer and history accounting as prior range-only
            # simulation, with new explicit source-access guidance.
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
            raise TextSubmissionBlocked("Offline source access blocked: "+str(exc)) from exc
