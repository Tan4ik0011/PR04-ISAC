"""Run a frozen set of new requirements against the HTTP deployment."""
import json
from eval.gate import inspect_decision
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def main():
    root=Path(__file__).resolve().parents[1]
    cases=json.loads((root/"eval/transfer.json").read_text(encoding="utf-8-sig"))
    report=[]
    for case in cases:
        req=Request("http://127.0.0.1:8000/api/tests",data=json.dumps({"profile":"decision","text":case["text"]}).encode(),headers={"Content-Type":"application/json"})
        try:
            with urlopen(req,timeout=160) as r: result=json.load(r)
        except HTTPError as e:
            result=json.load(e)
        matched=False
        if result.get("pytest"):
            row, expected, field = inspect_decision(result["pytest"])
            actual = row[field]
            matched = (field == case["field"] and type(actual) is type(case["value"])
                       and actual == case["value"] and expected is case["accepted"])
        report.append({"case":case["id"],"match":matched,**result})
        (root/"evidence/transfer.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
        print(case["id"],result["status"],matched,flush=True)
if __name__=="__main__": main()
