import unittest

try:
    import yaml  # noqa: F401

    from trusted_analytics.semantic import Catalog, MetricError

    HAS_YAML = True
except ModuleNotFoundError:
    HAS_YAML = False

from trusted_analytics.guardrails import validate_readonly_sql


@unittest.skipUnless(HAS_YAML, "pyyaml não instalado")
class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = Catalog.load()

    def test_loads_metrics(self):
        names = {m.name for m in self.catalog.list_metrics()}
        self.assertIn("revenue", names)
        self.assertIn("late_delivery_rate", names)

    def test_every_metric_query_passes_the_guard(self):
        for m in self.catalog.list_metrics():
            for dims in ([], list(m.dimensions[:1])):
                sql = self.catalog.build_query(m.name, dims)
                validate_readonly_sql(sql)

    def test_query_shape(self):
        sql = self.catalog.build_query("revenue", ["purchase_month"], 12)
        self.assertIn("group by purchase_month", sql)
        self.assertTrue(sql.endswith("limit 12"))

    def test_rejects_unknown_metric(self):
        with self.assertRaises(MetricError):
            self.catalog.build_query("inventada")

    def test_rejects_dimension_not_in_catalog(self):
        with self.assertRaises(MetricError):
            self.catalog.build_query("revenue", ["customer_id; drop table x"])
        with self.assertRaises(MetricError):
            self.catalog.build_query("revenue", ["product_category"])

    def test_rejects_bad_limit(self):
        with self.assertRaises(MetricError):
            self.catalog.build_query("revenue", [], 0)


if __name__ == "__main__":
    unittest.main()
