# Redis playground

A local Redis in Docker, plus Python code to try out its features.

## Setup

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Run

```sh
docker compose up -d --build --wait   # start Redis
.venv/bin/python app.py               # test the connection
docker compose exec redis redis-cli   # interactive Redis shell
docker compose down                   # stop (add -v to also delete the data)
```

## API

```sh
.venv/bin/uvicorn api:app --reload    # interactive docs at http://localhost:8000/docs

curl -X PUT localhost:8000/keys/name -H 'Content-Type: application/json' -d '{"value": "redis", "ttl": 120}'
curl localhost:8000/keys/name
curl -X DELETE localhost:8000/keys/name
```

Leave out `ttl` to keep the key until you delete it.

## Sample database

```sh
.venv/bin/python seed_db.py   # creates (or rebuilds) shop.db
```
