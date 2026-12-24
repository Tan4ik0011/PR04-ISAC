import json
from pathlib import Path
from Backend.benchmark_stats import strict_benchmark_decision

ROOT = Path(__file__).resolve().parent
BASE = dict(config="GCC -O3", valid=True, sample_count=25, speedup=2,
            speedup_cv=0.02, speedup_ci_low=1.5)

def main():
    cases = json.loads((ROOT / "golden.json").read_text(encoding="utf-8-sig"))
    for case in cases:
        row = {**BASE, **case["input"]}
        actual = strict_benchmark_decision(
            dict(success=True, validation_passed=True, results=[row]),
            min_speedup=1, required_compilers=("GCC -O3",))
        if list(actual) != case["expected"]:
            raise AssertionError((case["id"], actual, case["expected"]))
        print(case["id"], *actual)
    print(f"{len(cases)} reference cases passed")

if __name__ == "__main__":
    main()

