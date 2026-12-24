"""Run three simultaneous inference requests against a running staging instance."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import time

def probe(_):
    body={"profile":"median_coverage","text":"Three distinct positive integer timings, coverage is 0.75. Use exactly the output keys values and coverage."}
    req=Request("http://127.0.0.1:8000/api/tests",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    start=time.monotonic()
    try:
        with urlopen(req, timeout=160) as r:
            status=r.status
            result=json.load(r)
    except HTTPError as e:
        status=e.code
        result=json.load(e)
    return {"http":status,"status":result.get("status"),"elapsed":round(time.monotonic()-start,3),"attempts":result.get("attempts")}

if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(probe,range(3)))
    Path("evidence/inference-load.json").write_text(json.dumps(rows,indent=2))
    print([(x["http"],x["elapsed"]) for x in rows])
