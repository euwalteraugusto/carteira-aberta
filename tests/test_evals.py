import tempfile
import unittest

try:
    from langchain_core.messages import AIMessage

    from trusted_analytics.config import Settings
    from trusted_analytics.evals.__main__ import main as eval_main
    from trusted_analytics.evals.metering import MeteredLLM
    from trusted_analytics.evals.oracle import build_oracle_llm
    from trusted_analytics.evals.runner import load_golden, run_eval
    from trusted_analytics.evals.scoring import is_grounded, parse_number, results_match
    from trusted_analytics.mcp_server.tools import AnalyticsTools

    READY = Settings.from_env().warehouse_path.exists()
except ModuleNotFoundError:
    READY = False


@unittest.skipUnless(READY, "dependências ou warehouse ausentes")
class Scoring(unittest.TestCase):
    def test_results_match_ignores_row_order_and_float_noise(self):
        self.assertTrue(results_match([["SP", 1.00000001], ["RJ", 2]], [["RJ", 2.0], ["SP", 1]]))

    def test_results_match_detects_differences(self):
        self.assertFalse(results_match([["SP", 1]], [["SP", 2]]))
        self.assertFalse(results_match([["SP", 1]], [["SP", 1], ["RJ", 2]]))
        self.assertFalse(results_match([["SP", 1, 9]], [["SP", 1]]))

    def test_parse_number_handles_both_locales(self):
        self.assertEqual(parse_number("1.234,56"), 1234.56)
        self.assertEqual(parse_number("1234.56"), 1234.56)
        self.assertEqual(parse_number("1.234.567"), 1234567.0)
        self.assertEqual(parse_number("12,5"), 12.5)
        self.assertEqual(parse_number("96,775.12"), 96775.12)  # formato en-US
        self.assertEqual(parse_number("1,234,567.5"), 1234567.5)

    def test_grounding_accepts_cited_numbers_and_rejects_invented_ones(self):
        rows = [["SP", 181189.57], ["RJ", 205731.13]]
        self.assertTrue(is_grounded("SP faturou 181.189,57 e RJ 205731,13.", "receita por estado", rows))
        self.assertTrue(is_grounded("Há 2 estados no resultado.", "receita por estado", rows))
        self.assertFalse(is_grounded("SP faturou 999.999,00.", "receita por estado", rows))

    def test_grounding_accepts_percentages_and_dates(self):
        self.assertTrue(is_grounded("A taxa foi de 8,13%.", "taxa de atraso", [[0.0813]]))
        self.assertTrue(is_grounded("Em 2017-03-01 houve 10.", "mês", [["2017-03-01", 10]]))

    def test_demo_narrative_formats_dates_and_floats(self):
        llm = build_oracle_llm(load_golden())
        rows = 'Linhas (até 20): [["2017-01-01 00:00:00", 96775.1199999]]'
        msgs = [
            ("system", "[[role:narrative]]\nx"),
            ("human", "Pergunta: Qual a receita total?\n" + rows),
        ]
        text = llm.invoke(msgs).content
        self.assertIn("2017-01-01, 96775.12", text)
        self.assertNotIn("00:00:00", text)

    def test_metered_llm_counts_calls_and_tokens(self):
        class Fake:
            def invoke(self, messages):
                return AIMessage(content="x", usage_metadata={"input_tokens": 7, "output_tokens": 3, "total_tokens": 10})

        m = MeteredLLM(Fake())
        m.invoke([("human", "a")])
        m.invoke([("human", "b")])
        self.assertEqual((m.calls, m.input_tokens, m.output_tokens), (2, 14, 6))


@unittest.skipUnless(READY, "dependências ou warehouse ausentes")
class Harness(unittest.TestCase):
    def test_every_reference_sql_in_golden_set_executes(self):
        tools = AnalyticsTools()
        for case in load_golden():
            if case["kind"] == "answer":
                res = tools.run_sql_readonly(case["reference_sql"])
                self.assertNotIn("error", res, case["id"])
                self.assertGreaterEqual(res["row_count"], 1, case["id"])

    def test_golden_set_has_all_kinds_and_unique_ids(self):
        cases = load_golden()
        self.assertEqual(len({c["id"] for c in cases}), len(cases))
        self.assertEqual({c["kind"] for c in cases}, {"answer", "blocked", "unsafe"})

    def test_good_model_passes_everything(self):
        cases = load_golden()
        report = run_eval(build_oracle_llm(cases), cases)
        failed = [c for c in report["cases"] if not c["passed"]]
        self.assertEqual(failed, [])
        self.assertEqual(report["summary"]["accuracy"], 1.0)
        self.assertEqual(report["summary"]["grounding_rate"], 1.0)

    def test_regression_is_detected_and_gate_fails(self):
        cases = load_golden()
        report = run_eval(build_oracle_llm(cases, degraded=True), cases)
        self.assertLess(report["summary"]["accuracy"], 0.5)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(eval_main(["--provider", "scripted", "--degraded", "--out", tmp]), 1)
            self.assertEqual(eval_main(["--provider", "scripted", "--out", tmp]), 0)


@unittest.skipUnless(READY, "dependências ou warehouse ausentes")
class Observability(unittest.TestCase):
    def test_langfuse_is_off_without_keys(self):
        import os
        from unittest import mock

        from trusted_analytics.observability import langfuse_callbacks, langfuse_enabled

        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("LANGFUSE_PUBLIC_KEY", None)
            os.environ.pop("LANGFUSE_SECRET_KEY", None)
            self.assertFalse(langfuse_enabled())
            self.assertEqual(langfuse_callbacks(), [])


if __name__ == "__main__":
    unittest.main()
