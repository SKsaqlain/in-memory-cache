"""Check that this machine can talk to the Redis container."""

import os
import sys

import redis

HOST = os.getenv("REDIS_HOST", "localhost")
PORT = int(os.getenv("REDIS_PORT", "6379"))


def main() -> None:
    client = redis.Redis(
        host=HOST, port=PORT, decode_responses=True, socket_connect_timeout=3
    )

    try:
        print(f"PING          -> {client.ping()}")

        client.set("playground:greeting", "hello from python", ex=60)
        print(f"GET           -> {client.get('playground:greeting')}")
        print(f"TTL (seconds) -> {client.ttl('playground:greeting')}")

        print(f"Redis version -> {client.info('server')['redis_version']}")
    except redis.ConnectionError as exc:
        sys.exit(
            f"Could not connect to Redis at {HOST}:{PORT}: {exc}\n"
            "Is the container running? Try: docker compose up -d --wait"
        )


if __name__ == "__main__":
    main()
