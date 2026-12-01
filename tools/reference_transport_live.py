"""Approval-gated factorial collection; no candidate execution. Default preflight only."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse,json,os,sqlite3

from src.runner import own_pilot_live_collection as live
from src.runner import own_pilot_durable_transport as d
from src.runner import own_pilot_protocol_candidate as p
from src.runner import own_crud_live_collection as crud
from src.runner.one_shot_text_transport import need,digest
from tools import reference_transport_collection as off

MODE="OWN_REF_TRANSPORT_APPROVED_COLLECTION_V1"
PROTOCOL="OWN-G3-REFERENCE-TRANSPORT-FACTORIAL-V1"
DIRECTORY="bim-markup-bench-own-reference-transport-luna-v1"
CAP=off.CAP
PIN=off.PIN
ROOT=off.f.f.ROOT
MOCK_PIN="d55a852b1f39e3723c16aed9bbf26c06a5bbd03d1a6c91ddf6b0f60e4d1d6c29"
MOCK_REPORT=ROOT/"reports/g3_reference_transport_mock_collection_20261201.json"


def local_root():
    value=os.environ.get("LOCALAPPDATA","")
    base=Path(value)
    need(bool(value) and base.is_absolute() and base.is_dir() and live._ordinary(base),
         "Trusted local appdata required")
    path=base/DIRECTORY
    need(not path.is_symlink() and (not path.exists() or (path.is_dir() and live._ordinary(path)))
         and not path.resolve().is_relative_to(ROOT.resolve()),"Unsafe private run directory")
    return path


def rates():
    result={"input":str(p.INPUT_RATE),"output":str(p.OUTPUT_RATE),
            "cached":str(live.CACHE_READ_RATE),"write_30m":str(live.CACHE_WRITE_RATE),
            "count_contingency":str(live.COUNT_ALLOWANCE_RATE)}
    need(result=={"input":"0.10","output":"0.50","cached":"0.01",
                 "write_30m":"0.125","count_contingency":"0.10"} and
         CAP==1200000 and off.RESERVE==7500,"Unreviewed price change")
    return result

def check_evidence():
    need(digest(MOCK_REPORT.read_bytes())==MOCK_PIN,"Mock evidence drift")
    rates()

def approval(root,sha,inputs):
    check_evidence()
    need(root==local_root() and root.is_dir() and live._ordinary(root),"Fixed private directory required")
    path=root/"approval.json"
    need(path.is_file() and live._ordinary(path) and 0<path.stat().st_size<=8192,"Approval absent")
    raw=path.read_bytes()
    need(type(sha) is str and len(sha)==64 and digest(raw)==sha,"Approval hash mismatch")
    a=crud.loads(raw)
    exact={"protocol_id":PROTOCOL,"manifest_sha256":PIN,"model":p.MODEL,
           "max_token_cost_usd":"1.20","approved_scope":"OWN_REF_TRANSPORT_144_SLOT_COLLECTION_ONLY",
           "cache_policy":live.CACHE_POLICY,"rates_per_million":rates(),
           "controls_sha256":off.CONTROL_PIN,"mock_report_sha256":MOCK_PIN,"authorize_collection":True,
           "authorize_own_source_transfer":True,"count_endpoint_cost_reviewed":True,
           "non_token_costs_reviewed":True,"authorize_candidate_execution":False}
    extra={"operator","approved_at_utc","expires_at_utc","organization","project"}
    need(type(a) is dict and set(a)==set(exact)|extra and
         all(type(a[k]) is type(v) and a[k]==v for k,v in exact.items()),"Approval scope mismatch")
    need(type(a["operator"]) is str and 0<len(a["operator"].strip())<=100,"Named operator required")
    start,end=live._date(a["approved_at_utc"]),live._date(a["expires_at_utc"])
    need(start<=datetime.now(timezone.utc)<end and end-start<=timedelta(hours=24),"Approval expired or future")
    cfg=live.configured_credentials()
    need(all(a[k]==cfg[k] for k in ("organization","project")),"Credential routing mismatch")
    inputs.verify()
    return a


class Ledger(off.Ledger):
    def __init__(self,root,inputs,sha):
        self.root=root;self.inputs=inputs;self.approval_sha=sha
        self.approval=approval(root,sha,inputs)
        self._wire_consumed=set()
        self.marker=root/"run-claimed.json"
        self.db=root/"collection.sqlite3"
        self.marker_bytes=d.render({"mode":MODE,"manifest_sha256":PIN,
                                    "approval_sha256":sha}).encode()
        self._safe_paths()
        # Claim the one private run before creating the DB. If initialization
        # crashes or the DB disappears, do not silently start a second run.
        new_run=not self.marker.exists()
        if new_run:
            need(not self.db.exists(),"Unclaimed database")
            with self.marker.open("xb") as f:
                f.write(self.marker_bytes);f.flush();os.fsync(f.fileno())
        else:
            need(self.db.is_file(),"Claimed run missing database; no restart")
        self._initializing=new_run
        try:
            self._check_marker()
            super().__init__(self.db,inputs)
        finally:self._initializing=False

    def _safe_paths(self):
        need(self.root==local_root() and self.root.is_dir() and live._ordinary(self.root),"Run directory changed")
        for path in (self.marker,self.db,Path(str(self.db)+"-wal"),Path(str(self.db)+"-shm"),Path(str(self.db)+"-journal")):
            need(not path.is_symlink() and (not path.exists() or
                 (path.is_file() and live._ordinary(path))),"Unsafe run artifact")

    def _check_marker(self):
        self._safe_paths()
        need(self.marker.is_file() and self.marker.stat().st_size==len(self.marker_bytes)
             and self.marker.read_bytes()==self.marker_bytes,"Run claim mismatch")

    def _connect(self):
        self._check_marker()
        if self._initializing:
            return super()._connect()
        need(self.db.is_file(),"Claimed database missing")
        # Never create missing state or repair an empty/replaced DB on reopen.
        # mode=rw forbids implicit creation even if the file vanishes.
        c=None
        try:
            c=sqlite3.connect(self.db.as_uri()+"?mode=rw",uri=True,isolation_level=None,timeout=10)
            c.row_factory=sqlite3.Row
            row=c.execute("SELECT body FROM policy WHERE id=1").fetchone()
            need(row is not None and row[0]==self._policy_body(),"Claimed database policy missing")
            tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            need({"policy","slots","count_artifacts","response_artifacts","evaluation_artifacts"}<=tables,
                 "Claimed database tables missing")
            need(c.execute("SELECT COUNT(*) FROM slots").fetchone()[0]==144,"Claimed roster missing")
            c.execute("PRAGMA busy_timeout=10000")
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA synchronous=FULL")
            return c
        except sqlite3.Error:
            if c is not None:c.close()
            need(False,"Claimed database unreadable; no restart")
        except BaseException:
            if c is not None:c.close()
            raise

    def _policy_body(self):
        return d.render({"mode":MODE,"manifest_sha256":PIN,"approval_sha256":self.approval_sha,
                         "controls_sha256":off.CONTROL_PIN,"mock_report_sha256":MOCK_PIN,
                         "rates_per_million":rates(),"cap_micro":CAP,"reserve_micro":off.RESERVE,"cache_policy":live.CACHE_POLICY})

    def recheck(self):
        self._check_marker()
        need(self.db.is_file(),"Claimed database missing")
        need(approval(self.root,self.approval_sha,self.inputs)==self.approval,"Approval changed")

    def claim(self,arm,stage):
        self.recheck()
        super().claim(arm,stage)

    def consume_wire(self,arm,stage):
        self.recheck()
        crud.Ledger.consume_wire(self,arm,stage)

    def snapshot(self):
        s=super().snapshot()
        s["mode"]=MODE;s["evidence_type"]="APPROVAL_GATED_COLLECTION_RECEIPTS"
        s["approval_sha256"]=self.approval_sha
        s["approved_spend_usd"]="1.20"
        s["reserved_estimated_micro_usd"]=s.pop("held_hypothetical_micro_usd")
        s["accounted_with_count_contingency_micro_usd"]=s.pop("accounted_hypothetical_micro_usd")
        s["potential_generation_attempts"]=sum(r["state"] in ("GENERATION_IN_FLIGHT","UNKNOWN_GENERATION")+d.TERMINAL for r in s["rows"])
        for k in ("real_provider_calls","model_launch_allowed"):s.pop(k)
        s["provider_invoice_reconciled"]=False
        s["candidate_execution_authorized"]=False
        return s


class Transport(live.LiveTransport):
    def _require_ledger(self,ledger):
        need(type(ledger) is Ledger,"Approved factorial ledger required")


def collect_next(ledger,tr):
    need(type(ledger) is Ledger and type(tr) is Transport and tr.ledger is ledger,"Transport binding")
    s=ledger.snapshot()
    if s["blocked"]:return s
    row=next((r for r in s["rows"] if r["state"] not in d.TERMINAL),None)
    if row is None:return s
    slot=row["arm"]
    if row["state"]=="RESERVED_UNSENT":
        ledger.claim(slot,"COUNT")
        try:raw=tr.send(slot,"COUNT")
        except Exception:
            ledger.unknown(slot,"COUNT");return ledger.snapshot()
        if not ledger.settle_count(slot,raw):return ledger.snapshot()
    ledger.claim(slot,"GENERATION")
    try:raw=tr.send(slot,"GENERATION")
    except Exception:
        ledger.unknown(slot,"GENERATION");return ledger.snapshot()
    ledger.settle_generation(slot,raw)
    return ledger.snapshot()


def preflight(inputs):
    inputs.verify();check_evidence()
    root=local_root()
    import openai,httpx
    try:live.configured_credentials();configured=True
    except (ValueError,OSError,RuntimeError):configured=False
    return {"status":"LOCAL_PREFLIGHT_ONLY","manifest_sha256":PIN,"slots":144,
            "model":p.MODEL,"configured_credentials_present":configured,
            "approval_file_present":(root/"approval.json").is_file(),
            "run_claim_present":(root/"run-claimed.json").is_file(),
            "db_present":(root/"collection.sqlite3").is_file(),
            "sdk_verified":openai.__version__==d.SDK_VERSION and httpx.__version__==d.HTTPX_VERSION,
            "reserve_micro":144*off.RESERVE,"cap_micro":CAP,
            "rates_per_million":rates(),"mock_report_sha256":MOCK_PIN,
            "provider_calls":0,"candidate_execution_authorized":False,"actual_model_access_verified":False}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--collect",action="store_true")
    ap.add_argument("--approval-sha256")
    args=ap.parse_args()
    with TemporaryDirectory(prefix="own-ref-transport-inputs-") as t:
        inputs=off.Inputs(Path(t))
        if not args.collect:
            print(json.dumps(preflight(inputs),sort_keys=True));return 0
        need(args.approval_sha256 is not None,"Explicit new approval hash required")
        ledger=Ledger(local_root(),inputs,args.approval_sha256)
        tr=Transport(ledger)
        try:
            s=collect_next(ledger,tr)
            print(json.dumps(s,sort_keys=True,indent=2))
            return 2 if s["blocked"] else 0
        finally:tr.close()


if __name__=="__main__":
    try:raise SystemExit(main())
    except (ValueError,RuntimeError,OSError) as exc:
        print(json.dumps({"status":"BLOCKED_LOCAL_ADMISSION","error_type":type(exc).__name__}))
        raise SystemExit(2)
