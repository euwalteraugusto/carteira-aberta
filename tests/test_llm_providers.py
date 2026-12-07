"""A construção dos provedores é testada sem rede e sem chaves reais."""

import os
import unittest
from unittest import mock

try:
    from trusted_analytics.agents.llm import get_llm

    READY = True
except ModuleNotFoundError:
    READY = False


@unittest.skipUnless(READY, "dependências de agentes ausentes")
class Providers(unittest.TestCase):
    def test_openai_compat_uses_the_configured_endpoint(self):
        env = {"LLM_BASE_URL": "https://exemplo.test/v1", "LLM_API_KEY": "chave-falsa",
               "LLM_MODEL": "modelo-x"}
        with mock.patch.dict(os.environ, env):
            llm = get_llm("openai_compat")
        self.assertEqual(llm.model_name, "modelo-x")
        self.assertIn("exemplo.test", str(llm.openai_api_base))
        self.assertEqual(llm.max_retries, 6)  # 429 é comum em planos gratuitos

    def test_openai_compat_requires_all_three_variables(self):
        for missing in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
            env = {"LLM_BASE_URL": "https://x.test/v1", "LLM_API_KEY": "k", "LLM_MODEL": "m"}
            env.pop(missing)
            with mock.patch.dict(os.environ, env, clear=True), self.assertRaises(RuntimeError):
                get_llm("openai_compat")

    def test_ollama_requires_a_model_and_unknown_provider_fails(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                get_llm("ollama")
            with self.assertRaises(ValueError):
                get_llm("inexistente")

    def test_anthropic_still_builds(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "chave-falsa"}):
            self.assertEqual(get_llm("anthropic").model, os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5"))


if __name__ == "__main__":
    unittest.main()
