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
| `api_cluster.py`, `docker-compose.cluster.yml` | The API on a three-node Redis Cluster |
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

## Redis Cluster

`api_cluster.py` is the same API backed by `RedisCluster`: three primary nodes on ports 7001-7003, separate from the single Redis above.

```sh
docker compose -f docker-compose.cluster.yml up -d --build
.venv/bin/python seed_db.py            # skip if shop.db already exists
.venv/bin/uvicorn api_cluster:app --reload --port 8001
```

Interactive API docs are at http://localhost:8001/docs. All the endpoints above work here too, plus `GET /cluster/nodes`, which shows how many keys each node holds.

### How sharding works

Every key maps to one of 16,384 hash slots (`CRC16(key) mod 16384`), and each node owns a range of them:

| Node | Slots |
|---|---|
| 7001 | 0-5460 |
| 7002 | 5461-10922 |
| 7003 | 10923-16383 |

The client keeps this map and sends each command straight to the owning node. Key responses include the `slot` and `node`:

```sh
curl -X PUT localhost:8001/keys/alpha -H 'Content-Type: application/json' -d '{"value": "a"}'   # slot 865, node 7001
curl -X PUT localhost:8001/keys/bravo -H 'Content-Type: application/json' -d '{"value": "b"}'   # slot 8623, node 7002
curl -X PUT localhost:8001/keys/echo -H 'Content-Type: application/json' -d '{"value": "e"}'    # slot 14438, node 7003
curl localhost:8001/cluster/nodes
```

Only the part of a key inside `{}` (a hash tag) is hashed, so `user:{42}:profile` and `user:{42}:orders` share a slot. Commands that touch several keys need them in the same slot.

### Cluster CLI

```sh
docker compose -f docker-compose.cluster.yml exec node1 redis-cli -c -p 7001
```

`-c` follows redirects to the node that owns a key. `cluster keyslot alpha` shows a key's slot. `keys *` lists only the keys on the node you are connected to.

### Limits of this setup

- There are no replicas, so losing a node makes its slots unavailable.
- All nodes run on one machine, so it shows how sharding behaves, not a performance gain.
- There is no password. Client ports are reachable only from your machine.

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

docker compose -f docker-compose.cluster.yml down      # stop the cluster
docker compose -f docker-compose.cluster.yml down -v   # stop it and delete its data
```

## Troubleshooting

- **`ModuleNotFoundError: No module named 'redis'`:** a `uvicorn` or `python` from outside `.venv` is running. Use the `.venv/bin/...` commands, or run `source .venv/bin/activate` first.
- **Could not connect, or `503 Redis is unreachable`:** start Redis with `docker compose up -d --wait`.
- **`503 Run seed_db.py first`:** `shop.db` is missing.
- **`503 Redis Cluster is unreachable`:** start it with `docker compose -f docker-compose.cluster.yml up -d`, then check `docker compose -f docker-compose.cluster.yml logs`.
