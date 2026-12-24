"""Uma regressão simulada derruba a nota e o gate sai com código 1.

Arquivo próprio porque roda o golden set inteiro: assim pode ser executado em paralelo."""

import contextlib
import io
import json
import tempfile
import unittest

from trusted_analytics.config import Settings
from trusted_analytics.evals.__main__ import main

READY = Settings.from_env().warehouse_path.exists()


@unittest.skipUnless(READY, "warehouse ausente")
class Gate(unittest.TestCase):
    def test_gate_fails(self):
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(out):
            code = main(["--provider", "scripted", "--degraded", "--out", tmp])
        self.assertEqual(code, 1)
        self.assertLess(json.loads(out.getvalue())["accuracy"], 0.5)


if __name__ == "__main__":
    unittest.main()
