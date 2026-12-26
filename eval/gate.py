"""Check the frozen transfer set. Only live generation is used for deployment."""
import ast
import json
from pathlib import Path

from engine import generate
from propose import render

ROOT = Path(__file__).resolve().parents[1]
MIN_MATCH = 5


def inspect_decision(code):
    """Read literals, then require exact agreement with a locally validated test."""
    if not isinstance(code, str) or len(code) > 4096:
        raise ValueError("Invalid test size or type")
    try:
        fn = ast.parse(code).body[-1]
        field = fn.name.removeprefix("test_boundary_")
        row = ast.literal_eval(fn.body[0].value)
        expected = ast.literal_eval(fn.body[-1].test.comparators[0])
        data = {"field": field, "value": row[field], "accepted": expected}
        if render("decision", data) != code:
            raise ValueError("Unexpected test template")
        return row, expected, field
    except (AttributeError, IndexError, KeyError, TypeError, SyntaxError,
            RecursionError, OverflowError) as exc:
        raise ValueError("Malformed decision test") from exc


def measure(case, result):
    if result.get("status") != "validated":
        return False, False
    try:
        row, expected, field = inspect_decision(result.get("pytest"))
    except ValueError:
        return False, False
    value = row[field]
    return True, (field == case["field"] and type(value) is type(case["value"])
                  and value == case["value"] and expected is case["accepted"])


def passes(rows):
    return (len(rows) == 6 and all(row["correct"] for row in rows)
            and sum(row["match"] for row in rows) >= MIN_MATCH)


def main():
    cases = json.loads((ROOT / "eval/transfer.json").read_text(encoding="utf-8-sig"))
    if len({c["id"] for c in cases}) != 6:
        raise ValueError("Expected six distinct transfer cases")
    rows = []
    for case in cases:
        result = generate("decision", case["text"])
        correct, match = measure(case, result)
        rows.append(dict(case=case["id"], correct=correct, match=match, seconds=result["seconds"],
                         attempts=result["attempts"], pytest=result["pytest"]))
    Path("quality-gate.json").write_text(json.dumps(rows, indent=2), encoding="utf8")
    print(f"Correct on reference: {sum(r['correct'] for r in rows)}/6; "
          f"exact input and outcome: {sum(r['match'] for r in rows)}/6.")
    raise SystemExit(0 if passes(rows) else 1)


if __name__ == "__main__":
    main()
