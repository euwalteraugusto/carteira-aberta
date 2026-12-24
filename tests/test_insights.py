import unittest

from trusted_analytics.config import Settings
from trusted_analytics.insights import br, build_insights, hiring_title, trend
from trusted_analytics.mcp_server.tools import AnalyticsTools

READY = Settings.from_env().warehouse_path.exists()


class Wording(unittest.TestCase):
    def test_titles_follow_the_numbers(self):
        self.assertEqual(trend(100, 84), "caíram 16%")
        self.assertEqual(trend(100, 120), "cresceram 20%")
        self.assertEqual(trend(1000, 1004), "ficaram estáveis")

    def test_title_says_when_the_drop_happened(self):
        self.assertEqual(hiring_title({2022: 100, 2023: 75, 2024: 80, 2025: 81}),
                         "As contratações em TI caíram 25% em 2023; desde então, +8%")
        self.assertEqual(hiring_title({2022: 100, 2023: 98, 2024: 95}),
                         "As contratações em TI caíram 5% de 2022 a 2024")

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
