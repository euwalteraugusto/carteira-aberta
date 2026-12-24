"""Filtros do catálogo: valores vêm do modelo e do usuário, então são tratados como hostis."""

import json
import unittest

from trusted_analytics.agents import build_graph, run_question
from trusted_analytics.config import Settings
from trusted_analytics.guardrails import validate_readonly_sql
from trusted_analytics.mcp_server.tools import AnalyticsTools
from trusted_analytics.semantic import Catalog, MetricError
from trusted_analytics.testing import ScriptedLLM

READY = Settings.from_env().warehouse_path.exists()


class FilterSql(unittest.TestCase):
    catalog = Catalog.load()

    def build(self, **filters):
        return self.catalog.build_query("saldo", [], filters=filters)

    def test_quotes_are_escaped_and_the_query_stays_a_single_select(self):
        sql = self.build(uf="SP' or 1=1 --", ocupacao="d'água")
        self.assertIn("'SP'' or 1=1 --'", sql)
        self.assertIn("'d''água'", sql)
        validate_readonly_sql(sql)

    def test_dates_and_years_only_accept_the_expected_format(self):
        self.assertIn("date '2026-10-01'", self.build(mes="2026-10"))
        self.assertIn("ano in (2022, 2026)", self.build(ano=[2022, "2026"]))
        for bad in ({"ano": "2026) or (1=1"}, {"mes": "2026-13"}, {"mes": "outubro"}, {"ano": 26}):
            with self.assertRaises(MetricError, msg=str(bad)):
                self.build(**bad)

    def test_unknown_filters_and_odd_values_are_rejected(self):
        for bad in ({"salario": 1}, {"uf": []}, {"uf": ""}, {"uf": True}, {"uf": {"a": 1}},
                    {"uf": ["SP"] * 21}):
            with self.assertRaises(MetricError, msg=str(bad)):
                self.build(**bad)

    def test_small_samples_are_hidden_only_when_detailing(self):
        detailed = self.catalog.build_query("salario_mediano_ti", ["ocupacao"])
        self.assertIn("having count(salario) >= 30", detailed)
        self.assertNotIn("having", self.catalog.build_query("salario_mediano_ti"))


@unittest.skipUnless(READY, "warehouse ausente")
class FilterResults(unittest.TestCase):
    def test_text_filters_ignore_case_and_accents(self):
        tools = AnalyticsTools()
        a = tools.query_metric("admissoes", filters={"ocupacao": "Cientista de Dados", "uf": "sp"})
        b = tools.query_metric("admissoes", filters={"ocupacao": "cientista de dados", "uf": "SP"})
        self.assertGreater(a["rows"][0][0], 0)
        self.assertEqual(a["rows"], b["rows"])

    def test_a_filter_that_matches_nothing_is_not_an_answer(self):
        """Um agregado sem linhas devolve NULL; antes isso passava como resposta."""
        plan = json.dumps({"strategy": "metric", "metric": "saldo", "filters": {"uf": "XX"}})
        llm = ScriptedLLM({"planner": plan, "sql_agent": '{"sql": ""}', "narrative": "ok"})
        out = run_question(build_graph(llm), "Qual o saldo em XX?")
        self.assertEqual(out["status"], "failed")


if __name__ == "__main__":
    unittest.main()
