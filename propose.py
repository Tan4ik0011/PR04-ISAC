"""Generate data-only regression cases for two reviewed ISAC interfaces."""
import argparse
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen

from Backend.benchmark_stats import strict_benchmark_decision

ROOT = Path(__file__).resolve().parent
BASE = dict(config="GCC -O3", valid=True, sample_count=25, speedup=2,
            speedup_cv=0.02, speedup_ci_low=1.5)
FORMATS = {
    "median_coverage": "Return JSON with values (three distinct positive integers) and coverage (number).",
    "decision": "Return JSON with field, value, accepted (boolean). Change one numeric field of " + json.dumps(BASE),
}


def parse(raw):
    raw = raw.strip()
    if raw.startswith("```"):
        raw = "\n".join(raw.splitlines()[1:-1])
    return json.loads(raw)


def validate(profile, data):
    if type(data) is not dict:
        raise ValueError("Expected one JSON object.")
    if profile == "median_coverage":
        if set(data) != {"values", "coverage"}:
            raise ValueError(FORMATS[profile])
        values = data["values"]
        if not (type(values) is list and len(values) == 3 and
                all(type(v) is int and 0 < v < 1000000 for v in values) and len(set(values)) == 3):
            raise ValueError(FORMATS[profile])
        if type(data["coverage"]) not in (float, int) or data["coverage"] != 1 - 2 * 0.5**len(values):
            raise ValueError("Recompute both tails of the binomial order-statistic interval.")
    else:
        if set(data) != {"field", "value", "accepted"} or data["field"] not in (
                "sample_count", "speedup", "speedup_cv", "speedup_ci_low"):
            raise ValueError(FORMATS[profile])
        if type(data["accepted"]) is not bool or type(data["value"]) not in (int, float) or not math.isfinite(data["value"]):
            raise ValueError(FORMATS[profile])
        row = {**BASE, data["field"]:data["value"]}
        actual, _ = strict_benchmark_decision(dict(success=True, validation_passed=True, results=[row]),
                                              min_speedup=1, required_compilers=("GCC -O3",))
        if actual != data["accepted"]:
            raise ValueError("Reference disagrees. Recheck the input and expectation.")


def render(profile, data):
    validate(profile, data)
    if profile == "median_coverage":
        return ("from Backend.benchmark_stats import median_confidence_interval\n\n\n"
                "def test_actual_coverage_for_three_observations():\n"
                f"    values = {data['values']!r}\n"
                "    low, high, actual = median_confidence_interval(values, confidence=0.95)\n"
                f"    assert (low, high, actual) == (min(values), max(values), {data['coverage']!r})\n")
    row = {**BASE, data["field"]:data["value"]}
    return ("from Backend.benchmark_stats import strict_benchmark_decision\n\n\n"
            f"def test_boundary_{data['field']}():\n    row = {row!r}\n"
            "    result = dict(success=True, validation_passed=True, results=[row])\n"
            "    accepted, _ = strict_benchmark_decision(result, min_speedup=1, required_compilers=('GCC -O3',))\n"
            f"    assert accepted is {data['accepted']!r}\n")



