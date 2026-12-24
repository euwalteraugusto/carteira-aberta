import unittest
from unittest import mock

try:
    from fastapi.testclient import TestClient
    from streamlit.testing.v1 import AppTest

    from trusted_analytics.api import app as app_module
    from trusted_analytics.api.service import AgentService
    from trusted_analytics.config import REPO_ROOT, Settings
    from trusted_analytics.evals.oracle import build_oracle_llm
    from trusted_analytics.evals.runner import load_golden

    READY = Settings.from_env().warehouse_path.exists()
except ModuleNotFoundError:
    READY = False

UI = str(REPO_ROOT / "ui" / "streamlit_app.py") if READY else ""
METRIC_Q = "Quantos desligamentos houve em cada estado em 2026?"
FREE_SQL_Q = "Quantas contratações em tecnologia tiveram salário acima de 10 mil reais em 2026?"


@unittest.skipUnless(READY, "dependências ou warehouse ausentes")
class UiEndToEnd(unittest.TestCase):
    """Interface -> API -> grafo -> DuckDB, sem rede (httpx roteado para o TestClient)."""

    def setUp(self):
        service = AgentService(build_oracle_llm(load_golden()), provider="demo")
        self.client = TestClient(app_module.create_app())
        for patcher in (
            mock.patch.object(app_module, "_service", return_value=service),
            mock.patch.dict("os.environ", {"API_URL": "http://127.0.0.1:8000"}),
            mock.patch("httpx.get", side_effect=lambda url, **kw: self._route("get", url, **kw)),
            mock.patch("httpx.post", side_effect=lambda url, **kw: self._route("post", url, **kw)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def _route(self, method, url, json=None, timeout=None):
        path = url.replace("http://127.0.0.1:8000", "")
        resp = self.client.post(path, json=json) if method == "post" else self.client.get(path)
        resp.raise_for_status()
        return resp

    def test_answer_flow_shows_answer_chart_and_sql(self):
        at = AppTest.from_file(UI, default_timeout=60).run()
        self.assertFalse(at.exception)
        at.text_input(key="question").set_value(METRIC_Q)
        at.button(key="ask").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Resultado da consulta" in s.value for s in at.success))
        self.assertTrue(any("select" in c.value for c in at.code))

    def test_page_opens_with_findings_and_the_limits_of_the_data(self):
        at = AppTest.from_file(UI, default_timeout=60).run()
        self.assertFalse(at.exception)
        self.assertEqual(len(at.metric), 4)
        text = " ".join(m.value for m in at.markdown)
        self.assertIn("As contratações em TI", text)
        self.assertIn("Eles mostram o que mudou, não se foi a IA", text)

    def test_works_in_a_single_process_without_the_api(self):
        with mock.patch.dict("os.environ", {"API_URL": "", "LLM_PROVIDER": "demo"}):
            at = AppTest.from_file(UI, default_timeout=60).run()
            at.text_input(key="question").set_value(METRIC_Q)
            at.button(key="ask").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Resultado da consulta" in s.value for s in at.success))

    def test_unsupported_question_shows_warning(self):
        at = AppTest.from_file(UI, default_timeout=60).run()
        at.text_input(key="question").set_value("Qual a cor do céu?")
        at.button(key="ask").click().run()
        self.assertTrue(any("modo demo" in w.value for w in at.warning))

    def test_approval_flow(self):
        at = AppTest.from_file(UI, default_timeout=60).run()
        at.text_input(key="question").set_value(FREE_SQL_Q)
        at.checkbox(key="hitl").check()
        at.button(key="ask").click().run()
        self.assertTrue(any("Aprove" in w.value for w in at.warning))
        at.button(key="approve_yes").click().run()
        self.assertFalse(at.exception)
        self.assertTrue(any("Resultado da consulta" in s.value for s in at.success))


if __name__ == "__main__":
    unittest.main()
