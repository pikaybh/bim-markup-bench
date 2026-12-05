"""Render manuscript SVG figures using only pinned aggregate evidence (stdlib)."""
import argparse
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import escape
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE = ROOT / "reports/g3_paper_evidence_synthesis_20261202.json"
SHA = "e7a2303e4ec547d0ba695ef23b339c95069541af054a33dec95d146833a08275"
OUT = HERE / "figures"
ARMS = ("D_MANAGED", "I_NATIVE", "D_FULL")
NAMES = ("Managed XML", "Python", "Full XML")
COLORS = ("#176B87", "#B05A28", "#777B88")
STUDIES = (("own", "Internal"), ("v1", "External V1"), ("v2", "External V2"))

def load(raw):
    if hashlib.sha256(raw).hexdigest() != SHA:
        raise ValueError("Frozen evidence digest mismatch")
    return json.loads(raw)

def text(x, y, s, size=14, color="#263238", anchor="start", bold=False):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{700 if bold else 400}">{escape(str(s))}</text>')

def rect(x, y, w, h, color):
    return f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" fill="{color}"/>'

def line(x1, y1, x2, y2, color="#ADB5BD", width=1):
    return f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" stroke="{color}" stroke-width="{width}"/>'

def svg(title, subtitle, height, elements, footer):
    width=960
    body=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
          f'<title>{escape(title)}</title>', f'<desc>{escape(subtitle)}</desc>',
          rect(0,0,width,height,"#FFFFFF"), '<g font-family="Arial, Helvetica, sans-serif">',
          text(28,36,title,23,bold=True), text(28,60,subtitle,13)]
    body.extend(elements)
    body.extend([line(28,height-44,932,height-44),text(28,height-22,footer,11),"</g></svg>"])
    result="\n".join(body)+"\n"
    ET.fromstring(result)
    return result

def strict(d):
    elements=[]
    x0,w=225,540
    for tick in range(0,101,25):
        x=x0+w*tick/100
        elements.extend([line(x,92,x,476,"#E0E5E8"),text(x,85,f"{tick}%",12,anchor="middle")])
    for k,(study,name) in enumerate(STUDIES):
        y=112+k*126
        elements.append(text(28,y+4,name,15,bold=True))
        for i,(a,label,c) in enumerate(zip(ARMS,NAMES,COLORS)):
            row=d["studies"][study]["by_arm"][a]; n=row["attempts"]
            p,u=row["pass"],row["unresolved"]
            assert p+u+row["fail"]==n and n>0
            lo,hi=row["strict_rate_bounds"]
            assert abs(lo-p/n)<1e-12 and abs(hi-(p+u)/n)<1e-12
            yy=y+18+i*28
            elements.extend([text(28,yy+14,label,13),rect(x0,yy,w*lo,19,c)])
            if u:
                # The upper range is a bound, not a confidence interval.
                elements.extend([rect(x0+w*lo,yy,w*(hi-lo),19,"#D9DDE0"),
                                 line(x0+w*hi,yy-2,x0+w*hi,yy+21,"#40474C",2)])
            rate=f"{100*lo:.1f}%" if not u else f"{100*lo:.1f}–{100*hi:.1f}%"
            elements.append(text(790,yy+14,f"{p}/{n} | {rate}",12))
    return svg("Strict editing success by study","Confirmed successes; gray extension = unresolved-outcome identification bound",546,elements,
               "Internal: 12 repeated tasks, 48 slots/arm. V1/V2: same 11 tasks, independent scorer. No pooled comparison.")

def tokens(d):
    elements=[]; x0,w=225,650
    for tick in range(0,101,20):
        x=x0+w*tick/100
        elements.extend([line(x,92,x,350,"#E0E5E8"),text(x,85,f"{tick}%",12,anchor="middle")])
    for k,(study,name) in enumerate(STUDIES):
        row=d["studies"][study]["managed_vs_python"]
        y=110+k*83
        elements.append(text(28,y+3,name,15,bold=True))
        for i,(key,label,c) in enumerate((("output_reduction_fraction","Output","#176B87"),("total_reduction_fraction","Total","#A5AAB0"))):
            value=row[key]*100; yy=y+12+i*25
            assert 0<=value<=100
            elements.extend([text(128,yy+14,label,13),rect(x0,yy,w*value/100,17,c),
                             text(x0+w*value/100+9,yy+14,f"{value:.3f}%" if value<1 else f"{value:.2f}%",13,bold=True)])
    return svg("Managed XML token savings relative to Python","All-attempt reduction = 1 − managed / Python; same 0–100% scale",410,elements,
               "Reasoning tokens are included in output. External shared input dominates totals; token savings are not invoice savings.")

def pipeline(d):
    elements=[]; x0,w=225,610
    stages=(("SUBMISSION_REJECTED_OR_INCOMPLETE","Submission reject","#A5AAB0"),
            ("XML_COMPILER_REJECTED","Compiler reject","#D6A24D"),
            ("PYTHON_CANDIDATE_EXCEPTION","Candidate exception","#B05A28"),
            ("NATIVE_TIME_LIMIT","Time limit","#8D6E9C"),
            ("INDEPENDENT_IFC_SCORED","Native scored","#176B87"))
    # Two legend rows keep labels from colliding in the journal-width export.
    for j,(_,label,c) in enumerate(stages):
        col=j%3; row=j//3; xx=28+col*300; yy=87+row*25
        elements.extend([rect(xx,yy,14,14,c),text(xx+22,yy+12,label,13)])
    for i,(a,label) in enumerate(zip(ARMS,NAMES)):
        r=d["studies"]["v2"]["by_arm"][a]; n=r["attempts"]; stat=r["statuses"]
        assert n==11 and sum(stat.values())==n and not(set(stat)-{k for k,_,_ in stages})
        assert stat.get("INDEPENDENT_IFC_SCORED",0)==r["native_ifc_outputs"]
        y=155+i*65; x=x0
        elements.append(text(28,y+23,label,15,bold=True))
        for key,_,c in stages:
            v=stat.get(key,0)
            if v:
                span=w*v/n
                elements.extend([rect(x,y,span,34,c),text(x+span/2,y+22,str(v),14,"#FFFFFF" if c in ("#176B87","#B05A28","#8D6E9C") else "#263238","middle",True)])
                x+=span
        elements.append(text(850,y+22,f'{r["pass"]}/{n} strict',12,bold=True))
    return svg("External V2 terminal pipeline stages","11 attempts per arm; scored native outputs may still fail the independent strict criterion",390,elements,
               "Stage counts are not causal failure attribution. The 11-task cohort is developmental and not held out.")

def quality(d):
    elements=[]; x0,w=225,570
    for tick in range(0,101,25):
        x=x0+w*tick/100
        elements.extend([line(x,92,x,460,"#E0E5E8"),text(x,85,f"{tick}%",12,anchor="middle")])
    groups=[("All tasks",d["studies"]["v2"]["by_arm"])]
    groups += [(op.title(),d["studies"]["v2"]["by_operation"][op]) for op in ("create","delete","update")]
    for k,(label,group) in enumerate(groups):
        y=110+k*88
        elements.append(text(28,y+2,label,15,bold=True))
        for i,(a,c,name) in enumerate(zip(ARMS,COLORS,NAMES)):
            r=group[a]
            if k==0:
                lo,hi=r["mean_itt_bounds"]; assert lo==hi
                val=lo
            else: val=r["mean_itt"]
            assert 0<=val<=1
            yy=y+9+i*22
            elements.extend([text(115,yy+13,name,12),rect(x0,yy,w*val,16,c),text(815,yy+13,f"{100*val:.2f}%  (n={r['attempts']})",12)])
    return svg("External V2 mean all-attempt composite score","Independent geometry/semantics/topology metric; defined pipeline failures contribute zero",520,elements,
               "Operation groups: create n=4, delete n=3, update n=4 per arm. Descriptive small samples, not inferential comparisons.")

def render(d):
    return {"fig_strict_success.svg":strict(d),"fig_token_savings.svg":tokens(d),
            "fig_v2_pipeline.svg":pipeline(d),"fig_v2_composite.svg":quality(d)}

def main():
    p=argparse.ArgumentParser(); p.add_argument("--check",action="store_true"); args=p.parse_args()
    raw=EVIDENCE.read_bytes(); d=load(raw)
    # Negative check: a one-byte mutation must fail even when valid JSON remains.
    try: load(raw+b" ")
    except ValueError: pass
    else: raise AssertionError("Evidence digest guard failed")
    for name,content in render(d).items():
        path=OUT/name; data=content.encode("utf8")
        if args.check:
            if path.read_bytes()!=data: raise ValueError(f"Figure drift: {name}")
        else:
            OUT.mkdir(exist_ok=True)
            path.write_bytes(data)
        print(name,hashlib.sha256(data).hexdigest())

if __name__=="__main__":main()
