import asyncio
import unittest

try:
    import duckdb  # noqa: F401

    from trusted_analytics.config import Settings
    from trusted_analytics.mcp_server.tools import AnalyticsTools

    READY = Settings.from_env().warehouse_path.exists()
except ModuleNotFoundError:
    READY = False


@unittest.skipUnless(READY, "duckdb ou warehouse ausente")
class ToolsReturnErrorsAsData(unittest.TestCase):
    def setUp(self):
        self.tools = AnalyticsTools()

    def test_guard_error_is_returned_not_raised(self):
        res = self.tools.run_sql_readonly("drop table fct_orders")
        self.assertIn("error", res)
        self.assertEqual(res["error_type"], "SqlGuardError")

    def test_sql_error_is_returned(self):
        res = self.tools.run_sql_readonly("select coluna_inexistente from fct_orders")
        self.assertIn("error", res)

    def test_metric_error_is_returned(self):
        res = self.tools.query_metric("inventada")
        self.assertEqual(res["error_type"], "MetricError")

    def test_ok_path(self):
        res = self.tools.query_metric("orders_count", ["customer_state"], 3)
        self.assertNotIn("error", res)
        self.assertEqual(res["row_count"], 3)


@unittest.skipUnless(READY, "duckdb ou warehouse ausente")
class McpServerSmoke(unittest.TestCase):
    def test_tools_are_registered_and_callable(self):
        from trusted_analytics.mcp_server.server import mcp

        async def run():
            names = {t.name for t in await mcp.list_tools()}
            result = await mcp.call_tool("query_metric", {"metric": "revenue", "limit": 1})
            return names, result

        names, result = asyncio.run(run())
        self.assertEqual(
            names, {"list_metrics", "describe_table", "query_metric", "run_sql_readonly"}
        )
        self.assertIn("revenue", str(result))


if __name__ == "__main__":
    unittest.main()
