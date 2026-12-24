import json
from pathlib import Path
root = Path(__file__).resolve().parent
bundle = {name:(root/name).read_text(encoding="utf-8-sig") for name in ("Backend/benchmark_stats.py","propose.py")}
(root/"static/source.json").write_text(json.dumps(bundle),encoding="utf-8")
import statistics
results = json.loads((root / "evidence/http-eval.json").read_text(encoding="utf-8"))
metrics = dict(count=len(results), runnable=sum(row["http"] == 200 for row in results),
               exact=sum(row.get("matches_requested_input") is True for row in results),
               seconds=round(statistics.median(row["seconds"] for row in results), 2))
(root / "static/measurements.json").write_text(json.dumps(metrics), encoding="utf-8")
