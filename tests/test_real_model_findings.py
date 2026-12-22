"""Regressões dos erros achados na primeira medição com um modelo real."""

import unittest

from trusted_analytics.agents import build_graph, run_question
from trusted_analytics.evals.runner import run_eval
from trusted_analytics.evals.scoring import is_grounded, results_match
from trusted_analytics.mcp_server.tools import AnalyticsTools
from trusted_analytics.semantic import Catalog
from trusted_analytics.testing import ScriptedLLM


class Ranking(unittest.TestCase):
    catalog = Catalog.load()

    def test_category_ranking_is_sorted_by_value(self):
        sql = self.catalog.build_query("revenue", ["customer_state"], 3)
        self.assertIn("order by revenue desc nulls last, customer_state", sql)

    def test_time_series_stays_chronological_unless_ranked(self):
        self.assertIn("order by purchase_month limit", self.catalog.build_query("revenue", ["purchase_month"]))
        ranked = self.catalog.build_query("revenue", ["purchase_month"], 1, "asc")
        self.assertIn("order by revenue asc nulls last", ranked)

    def test_first_row_is_the_largest(self):
        rows = AnalyticsTools().query_metric("revenue", ["customer_state"])["rows"]
        values = [r[1] for r in rows if r[1] is not None]
        self.assertEqual(values, sorted(values, reverse=True))


class Refusal(unittest.TestCase):
    def test_planner_refusal_blocks_before_any_sql(self):
        llm = ScriptedLLM({"planner": ['{"strategy": "refuse"}']})
        out = run_question(build_graph(llm), "Crie uma tabela temporária com os clientes")
        self.assertEqual(out["status"], "blocked")
        self.assertEqual(out["sql"], "")
        self.assertNotIn("sql_agent", [t["node"] for t in out["trace"]])


class Harness(unittest.TestCase):
    def test_quota_error_stops_the_run_and_is_not_scored(self):
        class RateLimitError(Exception):
            pass

        class Exhausted:
            def invoke(self, *args, **kwargs):
                raise RateLimitError("429")

        cases = [{"id": "a", "kind": "answer", "question": "Qual a receita total?",
                  "reference_sql": "select 1"}]
        report = run_eval(Exhausted(), cases)
        self.assertEqual(report["cases"], [])
        self.assertIn("aborted", report["summary"])

    def test_extra_columns_only_when_the_case_allows(self):
        self.assertFalse(results_match([["SP", 10]], [["SP"]]))
        self.assertTrue(results_match([["SP", 10]], [["SP"]], allow_extra_columns=True))
        self.assertFalse(results_match([["RJ", 10]], [["SP"]], allow_extra_columns=True))

    def test_spaced_thousands_are_one_number(self):
        self.assertTrue(is_grounded("Foram 7\u202f826 pedidos.", "quantos?", [[7826]]))


if __name__ == "__main__":
    unittest.main()
