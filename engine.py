import json
import os
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen

from propose import FORMATS, parse, render

MODEL = "Qwen2.5-Coder-7B-Instruct"
DB = Path(os.environ.get("PR04_DB", "data/jobs.sqlite"))
def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, profile TEXT, status TEXT, attempts INTEGER, elapsed REAL)")
    return conn

def ask(messages):
    data = dict(model=MODEL, temperature=0, seed=42, max_tokens=256, messages=messages)
    req = Request(os.environ.get("QWEN_URL","http://127.0.0.1:18084/v1/chat/completions"),
                  data=json.dumps(data).encode(),headers={"Content-Type":"application/json"})
    with urlopen(req, timeout=45) as reply:
        return json.load(reply)["choices"][0]["message"]["content"]

def generate(profile, text, provider=ask):
    if profile not in FORMATS or not isinstance(text,str) or not 1 <= len(text.strip()) <= 4000:
        raise ValueError("Проверьте профиль и длину описания (1–4000 символов).")
    key = uuid.uuid4().hex
    start = time.monotonic()
    messages = [dict(role="system",content="Generate only a JSON test example. "+FORMATS[profile]),
                dict(role="user",content=text)]
    traces = []
    code = None
    status = "rejected"
    for _ in range(3):
        before = time.monotonic()
        try:
            raw = provider(messages)
        except (OSError, KeyError, IndexError, ValueError, TypeError):
            traces.append({"state":"unavailable","ms":round(1000*(time.monotonic()-before))})
            status = "unavailable"
            break
        try:
            code = render(profile, parse(raw))
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError) as exc:
            messages.extend([dict(role="assistant",content=raw),dict(role="user",content=str(exc))])
            state = "invalid"
        else:
            state = status = "validated"
        traces.append({"state":state,"ms":round(1000*(time.monotonic()-before))})
        if code: break
    elapsed = round(time.monotonic()-start,3)
    with closing(db()) as con, con:
        con.execute("INSERT INTO jobs VALUES (?,?,?,?,?)",(key,profile,status,len(traces),elapsed))
    return dict(id=key,status=status,attempts=traces,seconds=elapsed,pytest=code)
