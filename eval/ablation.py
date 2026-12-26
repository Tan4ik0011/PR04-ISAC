"""Compare the two prompt variants with one renderer, one model and the same inputs."""
import ast
import json
import statistics
from pathlib import Path
import engine
from propose import BASE, FORMATS

def main():
    root=Path(__file__).resolve().parents[1]
    cases=json.loads((root/"eval/golden.json").read_text(encoding="utf-8-sig"))
    modern=FORMATS["decision"]
    basic="Return JSON with field, value, accepted (boolean). Change one numeric field of "+json.dumps(BASE)
    rows=[]
    try:
        for i,case in enumerate(cases):
            for name,prompt in ([("basic",basic),("detailed",modern)] if i%2==0 else [("detailed",modern),("basic",basic)]):
                FORMATS["decision"]=prompt
                result=engine.generate("decision",case["requirement"])
                first=result["attempts"][0]["state"]=="validated"
                exact=False
                if result["pytest"]:
                    fn=ast.parse(result["pytest"]).body[-1]
                    data=ast.literal_eval(fn.body[0].value)
                    exact=all(type(data[k]) is type(v) and data[k]==v for k,v in case["input"].items())
                rows.append(dict(case=case["id"],variant=name,first_valid=first,exact=exact,**result))
                print(case["id"],name,result["status"],exact,flush=True)
    finally:
        FORMATS["decision"]=modern
    print({name:[sum(x["exact"] for x in rows if x["variant"]==name),statistics.median(x["seconds"] for x in rows if x["variant"]==name)] for name in ("basic","detailed")})
    (root/"evidence/ablation.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding="utf8")
if __name__=="__main__":main()
