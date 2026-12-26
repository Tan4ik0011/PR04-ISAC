"""Replay valid outputs against the next requirement to exercise the CI threshold."""
import json
from pathlib import Path
from eval.gate import ROOT, measure, passes

def main():
    report=json.loads(Path("quality-gate.json").read_text())
    cases=json.loads((ROOT/"eval/transfer.json").read_text(encoding="utf-8-sig"))
    assert [r["case"] for r in report] == [c["id"] for c in cases]
    rows=[]
    for i,case in enumerate(cases):
        sample=report[(i+1)%len(report)]
        correct,match=measure(case,{"status":"validated","pytest":sample["pytest"]})
        rows.append(dict(case=case["id"],correct=correct,match=match))
    Path("negative-control.json").write_text(json.dumps(rows,indent=2))
    print("Swapped test assignments:",sum(row["match"] for row in rows),"/",len(rows),"match")
    return 0 if passes(rows) else 1

if __name__=="__main__": raise SystemExit(main())
