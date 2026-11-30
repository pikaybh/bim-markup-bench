"""Local, cache-only reference BPE measurement worker (no IFC or model calls).

Run with the already installed Windows system Python, not the research venv.
The input is piped from trusted host; outputs contain only aggregate counts.
"""
from hashlib import sha256
import importlib.metadata
import json
import sys

VERSION="0.8.0"
ENCODINGS={
    "cl100k_base":"9fa30dfd4b3d3952e4c8d6d1894516f807406290fe80a21012cf97e564a11ba7",
    "o200k_base":"2a72408f092510e0837724888fc3314d241fb94460e8d7d83aeb5bcfffc9ef2a",
}


def main():
    import tiktoken
    import tiktoken.load
    if importlib.metadata.version("tiktoken")!=VERSION:
        raise RuntimeError("Reference tokenizer version differs")
    # tiktoken's public vocabulary files must already be cached. Refuse any
    # download or other file read fallback, even before reading source text.
    def deny_fetch(*args,**kwargs):
        raise RuntimeError("Reference vocabulary cache missing; no fetch permitted")
    tiktoken.load.read_file=deny_fetch
    counters={}
    for name,wanted in ENCODINGS.items():
        e=tiktoken.get_encoding(name)
        h=sha256()
        h.update(json.dumps([e.name,e._pat_str,e._special_tokens],
                            sort_keys=True,separators=(",",":")).encode())
        for token,rank in sorted(e._mergeable_ranks.items(),key=lambda x:x[1]):
            h.update(len(token).to_bytes(4,"big")+token+rank.to_bytes(4,"big"))
        if h.hexdigest()!=wanted:
            raise RuntimeError("Reference tokenizer fingerprint differs")
        counters[name]=e
    raw=sys.stdin.buffer.read(32_000_001)
    if not 0<len(raw)<=32_000_000:
        raise RuntimeError("Bounded reference batch required")
    texts=json.loads(raw.decode("utf8"))
    if (type(texts) is not dict or len(texts)>100 or
        not all(type(k) is str and type(v) is str and len(v.encode("utf8"))<=10_000_000
                for k,v in texts.items())):
        raise RuntimeError("Invalid text batch")
    report={"package_version":VERSION,"encoding_sha256":ENCODINGS,
            "counts":{k:{"utf8_bytes":len(v.encode("utf8")),
                         "sha256":sha256(v.encode("utf8")).hexdigest(),
                         **{n:len(e.encode_ordinary(v)) for n,e in counters.items()}}
                      for k,v in texts.items()}}
    sys.stdout.buffer.write(json.dumps(report,sort_keys=True).encode("utf8"))


if __name__=="__main__":
    main()
