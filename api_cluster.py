"""Same API as api.py, backed by a Redis Cluster instead of a single server."""

import json
import os
import time
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from redis.cluster import RedisCluster
from redis.exceptions import ConnectionError, RedisClusterException

from api import CACHE_KEY, CACHE_TTL, Item, query_category_stats, timed_response

app = FastAPI(title="Redis Cluster playground")


@lru_cache
def cluster() -> RedisCluster:
    """Connect on first use. One seed node is enough to discover the others."""
    return RedisCluster(
        host=os.getenv("REDIS_CLUSTER_HOST", "localhost"),
        port=int(os.getenv("REDIS_CLUSTER_PORT", "7001")),
        decode_responses=True,
        socket_connect_timeout=3,
    )


@app.exception_handler(ConnectionError)
@app.exception_handler(RedisClusterException)
def cluster_down(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Redis Cluster is unreachable"})


def location(key: str) -> dict:
    """Which hash slot a key maps to, and which node owns that slot."""
    return {
        "slot": cluster().keyslot(key),
        "node": cluster().get_node_from_key(key).name,
    }


@app.put("/keys/{key}")
def put_key(key: str, item: Item):
    cluster().set(key, item.value, ex=item.ttl)
    return {"key": key, "value": item.value, "ttl": item.ttl, **location(key)}


@app.get("/keys/{key}")
def get_key(key: str):
    value = cluster().get(key)
    if value is None:
        raise HTTPException(status_code=404, detail="Key not found")
    ttl = cluster().ttl(key)
    return {"key": key, "value": value, "ttl": None if ttl == -1 else ttl, **location(key)}


@app.delete("/keys/{key}")
def delete_key(key: str):
    if not cluster().delete(key):
        raise HTTPException(status_code=404, detail="Key not found")
    return {"deleted": key, **location(key)}


@app.get("/cluster/nodes")
def nodes():
    """How many keys each primary holds."""
    return {
        node.name: cluster().dbsize(target_nodes=node)
        for node in cluster().get_primaries()
    }


@app.get("/stats/categories/db")
def stats_without_cache():
    start = time.perf_counter()
    return timed_response("sqlite", query_category_stats(), start)


@app.get("/stats/categories/cached")
def stats_with_cache():
    start = time.perf_counter()
    cached = cluster().get(CACHE_KEY)
    if cached is not None:
        return timed_response("redis cluster (hit)", json.loads(cached), start)

    data = query_category_stats()
    cluster().set(CACHE_KEY, json.dumps(data), ex=CACHE_TTL)
    return timed_response("sqlite (cache miss)", data, start)
