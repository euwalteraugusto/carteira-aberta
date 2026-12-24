"""Regressões dos erros achados na primeira medição com um modelo real."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from trusted_analytics.agents import build_graph, run_question
from trusted_analytics.agents.nodes import Nodes, _extremes
from trusted_analytics.evals.__main__ import main as eval_main
from trusted_analytics.evals.runner import run_eval
from trusted_analytics.evals.scoring import is_grounded, results_match
from trusted_analytics.mcp_server.tools import AnalyticsTools
from trusted_analytics.memory import InMemoryStore
from trusted_analytics.semantic import Catalog
from trusted_analytics.testing import ScriptedLLM


class Ranking(unittest.TestCase):
    catalog = Catalog.load()

    def test_category_ranking_is_sorted_by_value(self):
        sql = self.catalog.build_query("saldo", ["uf"], 3)
        self.assertIn("order by saldo desc nulls last, uf", sql)

    def test_time_series_stays_chronological_unless_ranked(self):
        self.assertIn("order by mes limit", self.catalog.build_query("saldo", ["mes"]))
        ranked = self.catalog.build_query("saldo", ["mes"], 1, "asc")
        self.assertIn("order by saldo asc nulls last", ranked)

    def test_first_row_is_the_largest(self):
        rows = AnalyticsTools().query_metric("saldo", ["uf"])["rows"]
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
    CASES = tuple({"id": i, "kind": "answer", "question": "Qual o total de contratações?",
                   "reference_sql": "select sum(admissoes) from fct_emprego"} for i in ("a", "b"))

    def test_infrastructure_errors_stop_the_run_and_are_not_scored(self):
        for name in ("RateLimitError", "OpenAIConnectionError", "APITimeoutError"):
            error = type(name, (Exception,), {})

            class Broken:
                def invoke(self, *args, _error=error, **kwargs):
                    raise _error("falhou")

            report = run_eval(Broken(), self.CASES, trace=False)
            self.assertEqual(report["cases"], [], name)
            self.assertIn("aborted", report["summary"], name)

    def test_resume_keeps_previous_results_and_runs_only_what_is_missing(self):
        def llm():
            return ScriptedLLM({
                "planner": ['{"strategy": "metric", "metric": "admissoes"}'], "narrative": ["ok"]})

        first = run_eval(llm(), self.CASES[:1], trace=False)["cases"]
        self.assertTrue(first[0]["passed"])
        self.assertIn("admissoes", first[0]["extra"]["sql"])
        first[0]["passed"] = False  # uma reprovação anterior não pode ser refeita nem apagada
        report = run_eval(llm(), self.CASES, previous=first, trace=False)
        self.assertEqual([(c["id"], c["passed"]) for c in report["cases"]], [("a", False), ("b", True)])

    def test_resume_refuses_a_report_from_another_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / "old.json"
            old.write_text('{"version": "outra", "cases": []}', encoding="utf-8")
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                eval_main(["--provider", "scripted", "--resume", str(old), "--out", tmp])


class MonthlySeries(unittest.TestCase):
    def test_year_is_dropped_when_month_is_already_there(self):
        llm = ScriptedLLM({
            "planner": ['{"strategy": "metric", "metric": "saldo", "dimensions": ["mes", "ano"]}'],
            "narrative": ["ok"]})
        out = run_question(build_graph(llm), "Saldo mês a mês?")
        self.assertEqual(out["plan"]["dimensions"], ["mes"])
        self.assertEqual(len(out["rows"][0]), 2)


class MedianIsNotMean(unittest.TestCase):
    def test_median_is_never_described_as_an_average(self):
        llm = ScriptedLLM({
            "planner": ['{"strategy": "metric", "metric": "salario_mediano_ti"}'],
            "narrative": ["O profissional ganha, em média, R$ 5.000."]})
        self.assertIn("na mediana", run_question(build_graph(llm), "Quanto ganha?")["answer"])


class TechAreas(unittest.TestCase):
    def _areas(self, plan):
        llm = ScriptedLLM({"planner": [plan], "narrative": ["ok"]})
        return {r[0] for r in run_question(build_graph(llm), "Por área?")["rows"]}

    def test_listing_tech_areas_leaves_out_the_rest_of_the_economy(self):
        areas = self._areas('{"strategy": "metric", "metric": "saldo", "dimensions": ["area_ti"]}')
        self.assertIn("Dados", areas)
        self.assertNotIn("Fora de TI", areas)

    def test_metrics_that_are_already_only_tech_still_work(self):
        self.assertIn("Dados", self._areas(
            '{"strategy": "metric", "metric": "salario_mediano_ti", "dimensions": ["area_ti"]}'))


class HarnessScoring(unittest.TestCase):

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

    def test_extremes_label_only_reaches_the_model_in_long_lists(self):
        for n, expected in ((2, False), (30, True)):
            llm = ScriptedLLM({"narrative": ["ok"]})
            Nodes(llm, AnalyticsTools(), InMemoryStore()).narrative({
                "clean_question": "liste", "plan": {"strategy": "sql"},
                "result": {"columns": ["n"], "rows": [[i] for i in range(n)], "truncated": False}})
            self.assertEqual("Maior e menor de todas" in str(llm.calls[-1]), expected, n)

    def test_extremes_are_computed_over_every_row(self):
        """O modelo apontou abril/2018 como o maior mês; o certo era novembro/2017."""
        rows = [["2017-11", 1003862.14], ["2018-04", 1003592.98], ["2016-12", 10.9], ["x", None]]
        text = _extremes(["mes", "saldo"], rows)
        self.assertEqual(text, 'saldo: {"maior": ["2017-11", 1003862.14], "menor": ["2016-12", 10.9]}')
        self.assertIn('"maior": [72]', self._run(73)[1])
        self.assertEqual(_extremes(["n"], [[1]]), "(não se aplica)")


if __name__ == "__main__":
    unittest.main()
