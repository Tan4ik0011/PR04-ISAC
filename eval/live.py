"""Exercise the real HTTP service and verify the generated tests on ISAC."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from statistics import median
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
def fetch(path,body=None):
    req=Request("http://127.0.0.1:18087"+path,data=json.dumps(body).encode() if body else None,headers={"Content-Type":"application/json"})
    try:
        with urlopen(req, timeout=160) as r: return r.status,json.load(r)
    except HTTPError as exc:
        return exc.code,json.load(exc)

def main():
    process=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--port","18087"],cwd=ROOT,
                       env={**os.environ,"PR04_DB":str(ROOT/"data/eval.sqlite")},stdout=subprocess.DEVNULL)
    try:
        for i in range(60):
            try:
                if fetch("/health")[0]==200: break
            except OSError: time.sleep(.25)
        tickets=json.loads((ROOT/"eval/golden.json").read_text(encoding="utf-8-sig"))
        rows=[]
        for ticket in tickets:
            status,out=fetch("/api/tests",{"profile":"decision","text":ticket["requirement"]})
            row={"case_id":ticket["id"],"http":status,**out}
            if status==200:
                import ast
                tree=ast.parse(out["pytest"])
                fn=tree.body[-1]
                sample=ast.literal_eval(fn.body[0].value)
                row["matches_requested_input"]=all(type(sample[k]) is type(v) and sample[k]==v for k,v in ticket["input"].items())
                ns={}
                exec(compile(tree,"test_generated.py","exec"),ns)
                ns[fn.name]()
            rows.append(row)
            (ROOT/"evidence/http-eval.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf-8")
            print(ticket["id"],status,row.get("matches_requested_input"),flush=True)
        def timed(_):
            start=time.monotonic(); status,_=fetch("/health")
            return status,(time.monotonic()-start)*1000
        with ThreadPoolExecutor(max_workers=8) as pool:
            probes=list(pool.map(timed,range(80)))
        ms=sorted(t for _,t in probes)
        result={"path":"/health","concurrency":8,"requests":80,"success":sum(n==200 for n,_ in probes),
                "median_ms":round(median(ms),2),"p95_ms":round(ms[75],2)}
        (ROOT/"evidence/health-load.json").write_text(json.dumps(result,indent=2))
    finally:
        process.terminate();process.wait(timeout=15)

if __name__=="__main__": main()

