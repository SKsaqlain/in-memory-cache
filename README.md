# Redis playground

A small project for trying out Redis features: a local Redis in Docker, a FastAPI backend, and a SQLite database to compare reads with and without a cache.

## Requirements

- Docker with Compose
- Python 3.10 or newer

## Files

| File | Purpose |
|---|---|
| `Dockerfile`, `docker-compose.yml` | Local Redis 8 on port 6379 |
| `app.py` | Connection test |
| `api.py` | FastAPI backend |
| `seed_db.py` | Creates the sample database, `shop.db` |
| `requirements.txt` | Python dependencies |

## Quick start

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

docker compose up -d --build --wait   # start Redis
.venv/bin/python app.py               # test the connection
.venv/bin/python seed_db.py           # create (or rebuild) shop.db
.venv/bin/uvicorn api:app --reload    # start the API
```

Interactive API docs are at http://localhost:8000/docs.

## API

| Endpoint | What it does |
|---|---|
| `PUT /keys/{key}` | Store a value, with an optional `ttl` in seconds |
| `GET /keys/{key}` | Read a value and its remaining TTL |
| `DELETE /keys/{key}` | Delete a key |
| `GET /stats/categories/db` | Orders and revenue per category, always from SQLite |
| `GET /stats/categories/cached` | Same data, from Redis first and SQLite on a miss |

```sh
curl -X PUT localhost:8000/keys/name -H 'Content-Type: application/json' -d '{"value": "redis", "ttl": 120}'
curl localhost:8000/keys/name
curl -X DELETE localhost:8000/keys/name
```

Leave out `ttl` to keep the key until you delete it.

## Cache comparison

```sh
curl localhost:8000/stats/categories/db
curl localhost:8000/stats/categories/cached           # run twice: miss, then hit
curl -X DELETE localhost:8000/keys/stats:categories   # clear the cache
```

Each response includes `elapsed_ms`, the time spent fetching the data inside the endpoint (HTTP overhead not included). The server terminal logs it too.

Sample timings with 500,000 orders, on one local machine:

| Source | Time |
|---|---|
| SQLite | about 220 ms |
| SQLite, then stored in Redis (cache miss) | about 230 ms |
| Redis (cache hit) | under 1 ms |

The result is cached for 60 seconds. Changes to the database, such as re-running `seed_db.py`, don't clear the cache, so it can serve old data until it expires or you delete the key.

## Redis CLI

```sh
docker compose exec redis redis-cli
```

```
keys *                  # list keys (use scan on large or shared servers)
get stats:categories    # the cached result
ttl stats:categories    # seconds left; -1 means no expiry, -2 means no such key
```

## Stopping

```sh
docker compose down      # stop Redis, keep its data
docker compose down -v   # stop Redis and delete its data
```

## Troubleshooting

- **`ModuleNotFoundError: No module named 'redis'`:** a `uvicorn` or `python` from outside `.venv` is running. Use the `.venv/bin/...` commands, or run `source .venv/bin/activate` first.
- **Could not connect, or `503 Redis is unreachable`:** start Redis with `docker compose up -d --wait`.
- **`503 Run seed_db.py first`:** `shop.db` is missing.
