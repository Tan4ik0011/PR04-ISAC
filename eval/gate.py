"""Acceptance gate for six frozen prompts. A successful process permits deployment."""
import ast
import json
from pathlib import Path
from engine import generate
from Backend.benchmark_stats import strict_benchmark_decision

ROOT = Path(__file__).resolve().parents[1]
MIN_MATCH = 5

def measure(case, result):
    if result["status"] != "validated" or not result.get("pytest"):
        return False, False
    # Inspect the reviewed renderer's fixed pytest skeleton. Only literals are read.
    fn = ast.parse(result["pytest"]).body[-1]
    row = ast.literal_eval(fn.body[0].value)
    expected = ast.literal_eval(fn.body[-1].test.comparators[0])
    decision, _ = strict_benchmark_decision(
        dict(success=True, validation_passed=True, results=[row]),
        min_speedup=1, required_compilers=("GCC -O3",))
    correct = decision is expected
    value = row[case["field"]]
    return correct, (correct and type(value) is type(case["value"])
                     and value == case["value"] and expected is case["accepted"])

def passes(rows):
    return len(rows) == 6 and all(row["correct"] for row in rows) and sum(row["match"] for row in rows) >= MIN_MATCH

def main():
    cases=json.loads((ROOT/"eval/transfer.json").read_text(encoding="utf-8-sig"))
    rows=[]
    for case in cases:
        result=generate("decision",case["text"])
        correct,match=measure(case,result)
        rows.append(dict(case=case["id"],correct=correct,match=match,seconds=result["seconds"],
                         attempts=result["attempts"],pytest=result["pytest"]))
    Path("quality-gate.json").write_text(json.dumps(rows,indent=2),encoding="utf8")
    print(f"Correct on reference: {sum(r['correct'] for r in rows)}/6; exact input and outcome: {sum(r['match'] for r in rows)}/6.")
    raise SystemExit(0 if passes(rows) else 1)

if __name__=="__main__": main()
