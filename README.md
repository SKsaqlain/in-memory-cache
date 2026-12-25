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
