"""HTTP API for writing to and reading from Redis."""

import os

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
