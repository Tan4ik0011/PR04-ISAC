from contextlib import closing
from threading import BoundedSemaphore
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Response, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from engine import generate, db

app = FastAPI(title="ПР04 · ISAC")
slots = BoundedSemaphore(4)

class Ticket(BaseModel):
    profile: Literal["median_coverage","decision"]
    text: str = Field(min_length=1,max_length=4000,pattern=r"\S")

@app.get("/health")
def health():
    return {"ok":True}

@app.get("/api/metrics")
def metrics():
    with closing(db()) as con:
        return [{"status":s,"count":n,"mean_seconds":t} for s,n,t in con.execute(
            "SELECT status, count(*), round(avg(elapsed),3) FROM jobs GROUP BY status")]

@app.post("/api/tests", responses={
    429: {"description": "Generation capacity reached", "headers": {
        "Retry-After": {"schema": {"type": "integer"}, "description": "Seconds until retry"}
    }},
    503: {"description": "Model unavailable"},
})
def create(ticket: Ticket,response: Response):
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "Все четыре слота генерации заняты.", headers={"Retry-After":"5"})
    try:
        result = generate(ticket.profile,ticket.text)
    finally:
        slots.release()
    response.status_code = {"validated":200,"unavailable":503,"rejected":422}[result["status"]]
    return result

@app.get("/api/alerts")
def alerts():
    from monitor import connect
    with closing(connect()) as con:
        return [dict(at=at,state=state) for at,state in con.execute(
            "SELECT at,state FROM events ORDER BY seq DESC LIMIT 20")]

app.mount("/", StaticFiles(directory=Path(__file__).parent/"static",html=True),name="web")
