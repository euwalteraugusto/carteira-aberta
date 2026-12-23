"""Cliente Redis para os testes: servidor real quando TEST_REDIS_URL existe (CI), senão fakeredis."""

import os


def make_client():
    url = os.environ.get("TEST_REDIS_URL")
    if url:
        import redis

        client = redis.Redis.from_url(url, decode_responses=True)
        client.ping()
        client.flushdb()  # banco dedicado aos testes (ex.: /15)
        return client
    import fakeredis

    return fakeredis.FakeRedis(decode_responses=True)


def is_real() -> bool:
    return bool(os.environ.get("TEST_REDIS_URL"))
