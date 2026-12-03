"""Regenerate marked manuscript tables from immutable synthesis, offline."""
from pathlib import Path
import argparse,json,hashlib
ROOT=Path(__file__).resolve().parents[1]
E=ROOT/"reports/g3_paper_evidence_synthesis_20261202.json"
D=ROOT/"docs/manuscript/bim_markup_bench_draft_v0_1.md"
PIN="e7a2303e4ec547d0ba695ef23b339c95069541af054a33dec95d146833a08275"
A={"D_MANAGED":"Managed XML","I_NATIVE":"Python","D_FULL":"Full XML"}
def pct(x):return f"{100*x:.2f}"
def bounds(x):
    if x is None:return "—"
    return pct(x[0]) if x[0]==x[1] else pct(x[0])+"–"+pct(x[1])
def tables():
    b=E.read_bytes()
    if hashlib.sha256(b).hexdigest()!=PIN:raise ValueError("Frozen synthesis drift")
    s=json.loads(b)["studies"]
    lines=["**Table 1.** Strict outcomes and all-attempt usage. Bounds are not confidence intervals.",
      "", "| Study | Arm | Confirmed pass / n | Unresolved | Strict bounds (%) | Mean ITT bounds (%) | Output tokens | Total tokens |",
      "|---|---|---:|---:|---:|---:|---:|---:|"]
    for k,label in [("own","Internal"),("v1","External V1"),("v2","External V2")]:
        for a,name in A.items():
            r=s[k]["by_arm"][a]
            lines.append(f"| {label} | {name} | {r['pass']}/{r['attempts']} | {r['unresolved']} | {bounds(r['strict_rate_bounds'])} | {bounds(r['mean_itt_bounds'])} | {r['output_tokens']:,} | {r['total_tokens']:,} |")
    lines+=["","**Table 2.** Managed XML relative to Python, all attempts retained.","",
      "| Study | Output reduction (%) | Total reduction (%) | Strict difference bounds (pp) | Mean ITT difference bounds (pp) |",
      "|---|---:|---:|---:|---:|"]
    for k,label in [("own","Internal"),("v1","External V1"),("v2","External V2")]:
        r=s[k]["managed_vs_python"]
        lines.append(f"| {label} | {pct(r['output_reduction_fraction'])} | {100*r['total_reduction_fraction']:.3f} | {bounds(r['strict_difference_bounds_managed_minus_python'])} | {bounds(r['mean_difference_bounds_managed_minus_python'])} |")
    lines+=["","**Table 3.** V2 operation-level mean ITT scores (descriptive; small subgroups).","",
      "| Operation | Tasks | Managed XML | Python | Full XML |","|---|---:|---:|---:|---:|"]
    for op in ("create","delete","update"):
        r=s["v2"]["by_operation"][op]
        lines.append(f"| {op} | {r['D_MANAGED']['attempts']} | {r['D_MANAGED']['mean_itt']:.3f} | {r['I_NATIVE']['mean_itt']:.3f} | {r['D_FULL']['mean_itt']:.3f} |")
    return "\n".join(lines)+"\n"
def main():
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true");a=p.parse_args()
    s=D.read_text(encoding="utf8");start="<!-- BEGIN GENERATED TABLES -->\n";end="<!-- END GENERATED TABLES -->"
    if s.count(start)!=1 or s.count(end)!=1:raise ValueError("Table marker drift")
    left,tail=s.split(start);_,right=tail.split(end);out=left+start+tables()+end+right
    if a.check:
        if s!=out:raise ValueError("Manuscript table drift")
    else:D.write_bytes(out.encode())
    print("MANUSCRIPT_TABLES_OK",hashlib.sha256(out.encode()).hexdigest())
if __name__=="__main__":main()
