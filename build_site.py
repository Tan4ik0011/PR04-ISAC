import json
from pathlib import Path
root = Path(__file__).resolve().parent
bundle = {name:(root/name).read_text(encoding="utf-8-sig") for name in ("Backend/benchmark_stats.py","propose.py")}
(root/"static/source.json").write_text(json.dumps(bundle),encoding="utf-8")
