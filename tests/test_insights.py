import unittest

from trusted_analytics.config import Settings
from trusted_analytics.insights import br, build_insights, trend
from trusted_analytics.mcp_server.tools import AnalyticsTools

READY = Settings.from_env().warehouse_path.exists()


class Wording(unittest.TestCase):
    def test_titles_follow_the_numbers(self):
        self.assertEqual(trend(100, 84), "caíram 16%")
        self.assertEqual(trend(100, 120), "cresceram 20%")
        self.assertEqual(trend(1000, 1004), "ficaram estáveis")

    def test_brazilian_number_format(self):
        self.assertEqual(br(1234567.891, 2), "1.234.567,89")
        self.assertEqual(br(-1637), "-1.637")


@unittest.skipUnless(READY, "warehouse ausente")
class Findings(unittest.TestCase):
    def test_years_are_compared_over_the_same_months(self):
        tools = AnalyticsTools()
        data = build_insights(tools)
        hires = next(f for f in data["findings"] if f["id"] == "contratacoes")["rows"]
        manual = tools.run_sql_readonly(
            "select cast(ano as varchar), sum(admissoes) from fct_emprego "
            "where area_ti <> 'Fora de TI' and month(mes) <= 10 group by 1 order by 1"
        )["rows"]
        self.assertEqual(hires, manual)


if __name__ == "__main__":
    unittest.main()
