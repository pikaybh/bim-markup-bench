"""Independent native source-relative oracle for the fixed OWN wall CRUD cohort.

No markup/runtime compiler imports; only IFC source and result plus frozen
task parameters. Existing numeric STEP IDs are intentionally required for
surviving records in this small calibration (not a general IFC equivalence).
"""
from pathlib import Path
import json
from src.runner.one_shot_text_transport import need,digest
from tools.own_crud_cohort_candidate import CASES,MANIFEST
from src.runner.own_crud_native_core import evaluate_native,one

PIN="22e77d8df7f9a83cbd2a9447fe04e0db1b664f28fcf207239b52a7625e5e1a7b"
def evaluate(task_id,source,result):
    manifest=MANIFEST.read_bytes()
    need(digest(manifest)==PIN,"Cohort pin mismatch")
    m=json.loads(manifest)
    entry=one([x for x in m["cases"] if x["task_id"]==task_id],"Unknown task")
    case=one([x for x in CASES if x["id"]==task_id],"Unknown task specification")
    need(digest(json.dumps(case,sort_keys=True).encode())==entry["case_spec_sha256"],"Task spec drift")
    return evaluate_native(case,source,result,entry["source_sha256"])

def main():
    import sys
    try:
        need(len(sys.argv)==4,"Task/source/result required")
        print(json.dumps(evaluate(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])),sort_keys=True))
        return 0
    except (ValueError,RuntimeError,OSError,IndexError,KeyError) as exc:
        print(json.dumps({"status":"OWN_CRUD_NATIVE_REJECTED","reason":str(exc)[:240]}))
        return 2
if __name__=="__main__":raise SystemExit(main())
