"""Testes de integração: exigem duckdb e o warehouse gerado pelo `dbt build`.
Sem eles, os testes são pulados (o CI unitário continua verde)."""

import unittest

try:
    import duckdb

    from trusted_analytics.config import REPO_ROOT, Settings
    from trusted_analytics.guardrails import SqlGuardError
    from trusted_analytics.mcp_server import warehouse
    from trusted_analytics.semantic import Catalog

    SETTINGS = Settings.from_env()
    READY = SETTINGS.warehouse_path.exists()
except ModuleNotFoundError:
    READY = False


@unittest.skipUnless(READY, "duckdb ou warehouse ausente (rode o dbt build)")
class WarehouseIntegration(unittest.TestCase):
    def test_every_catalog_metric_executes(self):
        catalog = Catalog.load()
        for m in catalog.list_metrics():
            for dims in ([], list(m.dimensions[:1])):
                res = warehouse.run_readonly(SETTINGS, catalog.build_query(m.name, dims))
                self.assertGreaterEqual(res["row_count"], 1, m.name)
                self.assertEqual(res["columns"][-1], m.name)

    def test_revenue_matches_manual_sql(self):
        catalog = Catalog.load()
        via_metric = warehouse.run_readonly(SETTINGS, catalog.build_query("revenue"))["rows"][0][0]
        manual = warehouse.run_readonly(
            SETTINGS, "select sum(items_value) from fct_orders where order_status <> 'canceled'"
        )["rows"][0][0]
        self.assertAlmostEqual(via_metric, manual, places=2)

    def test_fact_tables_are_consistent(self):
        res = warehouse.run_readonly(
            SETTINGS,
            "select (select count(*) from fct_orders), (select count(distinct order_id) from fct_order_items)",
        )["rows"][0]
        self.assertGreater(res[0], 0)
        self.assertLessEqual(res[1], res[0])

    def test_row_limit_truncates(self):
        small = Settings(warehouse_path=SETTINGS.warehouse_path, sql_max_rows=5)
        res = warehouse.run_readonly(small, "select * from fct_orders")
        self.assertEqual(res["row_count"], 5)
        self.assertTrue(res["truncated"])

    def test_guard_blocks_write_before_reaching_db(self):
        with self.assertRaises(SqlGuardError):
            warehouse.run_readonly(SETTINGS, "delete from fct_orders")

    def test_database_itself_is_read_only(self):
        """Segunda camada: mesmo que o guardrail falhasse, o DuckDB recusa escrita."""
        con = warehouse._connect(SETTINGS)
        try:
            with self.assertRaises(duckdb.Error):
                con.execute("create table hack as select 1")
            with self.assertRaises(duckdb.Error):
                con.execute(f"select * from read_csv('{REPO_ROOT / 'data' / 'raw' / 'olist_orders_dataset.csv'}')")
        finally:
            con.close()

    def test_describe_table_whitelist(self):
        cols = warehouse.describe_table(SETTINGS, "fct_orders")
        self.assertIn("order_id", [c["column"] for c in cols])
        with self.assertRaises(ValueError):
            warehouse.describe_table(SETTINGS, "stg_orders")



@unittest.skipUnless(READY, "duckdb ou warehouse ausente (rode o dbt build)")
class QueryTimeout(unittest.TestCase):
    def test_expensive_query_is_interrupted_with_clear_message(self):
        import time

        fast = Settings(warehouse_path=SETTINGS.warehouse_path, sql_max_rows=10, sql_timeout_s=1.0)
        heavy = (
            "select count(*) from fct_orders a cross join fct_orders b "
            "cross join fct_orders c cross join fct_orders d"
        )
        start = time.perf_counter()
        with self.assertRaises(warehouse.QueryTimeoutError) as ctx:
            warehouse.run_readonly(fast, heavy)
        self.assertLess(time.perf_counter() - start, 10)
        self.assertIn("excedeu", str(ctx.exception))

if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(READY, "duckdb ou warehouse ausente (rode o dbt build)")
class AgentDatabaseIsRestricted(unittest.TestCase):
    def test_agent_database_contains_only_fact_tables(self):
        con = duckdb.connect(str(SETTINGS.warehouse_path), read_only=True)
        try:
            tables = {r[0] for r in con.execute("select table_name from duckdb_tables()").fetchall()}
            views = con.execute("select count(*) from duckdb_views() where not internal").fetchone()[0]
        finally:
            con.close()
        self.assertEqual(tables, {"fct_orders", "fct_order_items"})
        self.assertEqual(views, 0)

    def test_staging_tables_do_not_exist_for_the_agent(self):
        from trusted_analytics.mcp_server.tools import AnalyticsTools

        for table in ("stg_customers", "stg_orders", "olist_customers_dataset"):
            res = AnalyticsTools().run_sql_readonly(f"select * from {table}")
            self.assertIn("error", res, table)
