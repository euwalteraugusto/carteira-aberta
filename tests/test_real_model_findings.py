"""Regressões dos erros achados na primeira medição com um modelo real."""

import unittest

from trusted_analytics.agents import build_graph, run_question
from trusted_analytics.agents.nodes import Nodes, _extremes
from trusted_analytics.evals.runner import run_eval
from trusted_analytics.evals.scoring import is_grounded, results_match
from trusted_analytics.mcp_server.tools import AnalyticsTools
from trusted_analytics.memory import InMemoryStore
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


class PartialNarrative(unittest.TestCase):
    """O texto listava 20 de 27 estados sem avisar."""

    def _run(self, n, truncated=False):
        llm = ScriptedLLM({"narrative": ["ok"]})
        nodes = Nodes(llm, AnalyticsTools(), InMemoryStore())
        rows = [[i] for i in range(n)]
        out = nodes.narrative({
            "clean_question": "liste", "plan": {"strategy": "sql"},
            "result": {"columns": ["n"], "rows": rows, "truncated": truncated},
        })
        return out["answer"], str(llm.calls[-1])

    def test_all_states_reach_the_model(self):
        answer, prompt = self._run(27)
        self.assertIn("[26]", prompt)
        self.assertNotIn("Observação", answer)

    def test_partial_rows_are_disclosed_by_code(self):
        self.assertIn("todas as 73 linhas", self._run(73)[0])
        self.assertIn("só as primeiras linhas", self._run(500, truncated=True)[0])

    def test_extremes_are_computed_over_every_row(self):
        """O modelo apontou abril/2018 como o maior mês; o certo era novembro/2017."""
        rows = [["2017-11", 1003862.14], ["2018-04", 1003592.98], ["2016-12", 10.9], ["x", None]]
        text = _extremes(["purchase_month", "revenue"], rows)
        self.assertEqual(text, 'revenue: {"maior": ["2017-11", 1003862.14], "menor": ["2016-12", 10.9]}')
        self.assertIn('"maior": [72]', self._run(73)[1])
        self.assertEqual(_extremes(["n"], [[1]]), "(não se aplica)")


if __name__ == "__main__":
    unittest.main()
