"""HTTP API for writing to and reading from Redis."""

import json
import logging
import os
import sqlite3
import time
from pathlib import Path

import redis
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=3,
)

app = FastAPI(title="Redis playground")
log = logging.getLogger("uvicorn.error")  # shows up in the uvicorn terminal

DB_PATH = Path(__file__).with_name("shop.db")
CACHE_KEY = "stats:categories"
CACHE_TTL = 60  # seconds


class Item(BaseModel):
    value: str
    ttl: int | None = Field(default=None, gt=0, description="Seconds; omit to keep")


@app.exception_handler(redis.ConnectionError)
def redis_down(request: Request, exc: redis.ConnectionError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Redis is unreachable"})


@app.put("/keys/{key}")
def put_key(key: str, item: Item):
    client.set(key, item.value, ex=item.ttl)
    return {"key": key, "value": item.value, "ttl": item.ttl}


@app.get("/keys/{key}")
def get_key(key: str):
    value = client.get(key)
    if value is None:
        raise HTTPException(status_code=404, detail="Key not found")
    ttl = client.ttl(key)
    return {"key": key, "value": value, "ttl": None if ttl == -1 else ttl}


@app.delete("/keys/{key}")
def delete_key(key: str):
    if not client.delete(key):
        raise HTTPException(status_code=404, detail="Key not found")
    return {"deleted": key}


def query_category_stats() -> list[dict]:
    """The slow query: aggregates every order."""
    if not DB_PATH.exists():
        raise HTTPException(status_code=503, detail="Run seed_db.py first")
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        rows = db.execute(
            """
            SELECT p.category,
                   COUNT(*) AS orders,
                   ROUND(SUM(o.quantity * p.price), 2) AS revenue
            FROM orders o
            JOIN products p ON p.id = o.product_id
            GROUP BY p.category
            """
        ).fetchall()
    finally:
        db.close()
    return [dict(row) for row in rows]


def timed_response(source: str, data: list[dict], start: float) -> dict:
    elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
    log.info("category stats from %s took %.2f ms", source, elapsed_ms)
    return {"source": source, "elapsed_ms": elapsed_ms, "data": data}


@app.get("/stats/categories/db")
def stats_without_cache():
    start = time.perf_counter()
    return timed_response("sqlite", query_category_stats(), start)


@app.get("/stats/categories/cached")
def stats_with_cache():
    start = time.perf_counter()
    cached = client.get(CACHE_KEY)
    if cached is not None:
        return timed_response("redis (hit)", json.loads(cached), start)

    data = query_category_stats()
    client.set(CACHE_KEY, json.dumps(data), ex=CACHE_TTL)
    return timed_response("sqlite (cache miss)", data, start)
