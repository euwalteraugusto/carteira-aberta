import unittest

from trusted_analytics.guardrails import SqlGuardError, validate_readonly_sql


class AcceptedQueries(unittest.TestCase):
    def test_simple_select(self):
        self.assertEqual(validate_readonly_sql("select 1;"), "select 1")

    def test_cte(self):
        sql = "with a as (select 1 as x) select x from a"
        self.assertEqual(validate_readonly_sql(sql), sql)

    def test_forbidden_word_inside_string_literal_is_ok(self):
        validate_readonly_sql("select * from fct_orders where order_status = 'delete'")

    def test_comment_is_ignored(self):
        validate_readonly_sql("select 1 -- drop table x")
        validate_readonly_sql("select /* insert */ 1")

    def test_replace_function_is_ok(self):
        validate_readonly_sql("select replace(customer_city, 'a', 'b') from fct_orders")


class RejectedQueries(unittest.TestCase):
    def assertRejected(self, sql):
        with self.assertRaises(SqlGuardError, msg=sql):
            validate_readonly_sql(sql)

    def test_empty(self):
        self.assertRejected("")
        self.assertRejected("   ;  ")
        self.assertRejected("-- só comentário")

    def test_ddl_dml(self):
        for sql in (
            "drop table fct_orders",
            "delete from fct_orders",
            "insert into fct_orders values (1)",
            "update fct_orders set is_late = 1",
            "create table x as select 1",
            "alter table fct_orders add column x int",
            "truncate fct_orders",
        ):
            self.assertRejected(sql)

    def test_multiple_statements(self):
        self.assertRejected("select 1; select 2")
        self.assertRejected("select 1; drop table fct_orders")

    def test_hidden_write_inside_cte(self):
        self.assertRejected("with a as (select 1) insert into t select * from a")

    def test_external_access_and_admin(self):
        for sql in (
            "select * from read_csv('/etc/passwd')",
            "select * from read_parquet('x.parquet')",
            "attach 'other.db'",
            "copy fct_orders to 'out.csv'",
            "pragma database_list",
            "install httpfs",
            "set enable_external_access = true",
            "select * from glob('*')",
        ):
            self.assertRejected(sql)

    def test_must_start_with_select_or_with(self):
        self.assertRejected("describe fct_orders")
        self.assertRejected("from fct_orders")

    def test_unclosed_literal_or_comment(self):
        self.assertRejected("select 'abc")
        self.assertRejected("select /* abc")

    def test_comment_cannot_hide_second_statement(self):
        self.assertRejected("select 1 /* ok */; drop table x")

    def test_too_long(self):
        self.assertRejected("select " + "1," * 5000 + "1")


if __name__ == "__main__":
    unittest.main()
