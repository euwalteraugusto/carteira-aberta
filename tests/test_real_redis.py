"""Só roda com um Redis de verdade (CI define TEST_REDIS_URL); localmente é pulado."""

import os
import unittest
from unittest import mock

try:
    from redis_support import is_real, make_client
    from trusted_analytics.agents.cache import RedisAnswerCache
    from trusted_analytics.api.service import AgentService, connect_redis
    from trusted_analytics.config import Settings
    from trusted_analytics.memory.redis_store import RedisMemoryStore

    READY = is_real() and Settings.from_env().warehouse_path.exists()
except ModuleNotFoundError:
    READY = False


@unittest.skipUnless(READY, "precisa de TEST_REDIS_URL (Redis real) e do warehouse")
class AgainstRealRedis(unittest.TestCase):
    def test_connect_redis_and_service_backend(self):
        url = os.environ["TEST_REDIS_URL"]
        self.assertIsNotNone(connect_redis(url))
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "demo", "REDIS_URL": url}):
            svc = AgentService.from_env()
        self.assertEqual(svc.backend, "redis")

    def test_answer_is_cached_in_real_redis_across_service_instances(self):
        url = os.environ["TEST_REDIS_URL"]
        make_client()  # limpa o banco de testes
        question = "Quantos desligamentos houve em cada estado em 2026?"
        with mock.patch.dict(os.environ, {"LLM_PROVIDER": "demo", "REDIS_URL": url}):
            first = AgentService.from_env().ask(question)
            second = AgentService.from_env().ask(question)  # outra instância, mesmo Redis
        self.assertFalse(first["cache_hit"])
        self.assertTrue(second["cache_hit"])
        self.assertEqual(first["rows"], second["rows"])

    def test_memory_persists_and_expires_in_real_redis(self):
        client = make_client()
        RedisMemoryStore(client, ttl_s=60).remember("receita por estado", "fato")
        self.assertEqual(RedisMemoryStore(client).recall("receita estado"), ["fato"])
        key = next(iter(client.keys("ta:mem:item:*")))
        self.assertGreater(client.ttl(key), 0)

    def test_cache_ttl_is_applied_by_a_real_server(self):
        client = make_client()
        RedisAnswerCache(client, ttl_s=30).set("k", {"v": 1})
        self.assertTrue(0 < client.ttl("ta:cache:k") <= 30)


if __name__ == "__main__":
    unittest.main()
