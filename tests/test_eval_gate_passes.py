"""O pipeline correto passa no gate.

Arquivo próprio porque roda o golden set inteiro: assim pode ser executado em paralelo."""

import tempfile
import unittest

from trusted_analytics.config import Settings
from trusted_analytics.evals.__main__ import main

READY = Settings.from_env().warehouse_path.exists()


@unittest.skipUnless(READY, "warehouse ausente")
class Gate(unittest.TestCase):
    def test_gate_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(main(["--provider", "scripted", "--out", tmp]), 0)


if __name__ == "__main__":
    unittest.main()
