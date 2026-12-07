import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "download_olist.py"


def load_module():
    spec = importlib.util.spec_from_file_location("download_olist", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class ManualZip(unittest.TestCase):
    def test_extracts_a_manually_downloaded_zip_safely(self):
        mod = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            raw.mkdir()
            with zipfile.ZipFile(raw / "archive.zip", "w") as zf:
                for name in mod.EXPECTED:
                    zf.writestr(name, "a,b\n1,2\n")
                zf.writestr("../../fora.csv", "x")  # tentativa de sair da pasta
                zf.writestr("olist_geolocation_dataset.csv", "g")
            mod.RAW_DIR = raw
            self.assertEqual(mod.extract_zips(), 1)
            self.assertEqual(mod.missing_files(), [])
            self.assertFalse((Path(tmp) / "fora.csv").exists())
            self.assertFalse((raw.parent.parent / "fora.csv").exists())
            self.assertFalse(list(raw.glob("*.zip")))

    def test_real_zip_replaces_synthetic_data_and_clears_the_marker(self):
        mod = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            raw.mkdir()
            (raw / "SYNTHETIC.txt").write_text("sintético")
            for name in mod.EXPECTED:
                (raw / name).write_text("sintetico")
            with zipfile.ZipFile(raw / "archive.zip", "w") as zf:
                for name in mod.EXPECTED:
                    zf.writestr(name, "real")
            mod.RAW_DIR = raw
            self.assertEqual(mod.main(), 0)
            self.assertFalse((raw / "SYNTHETIC.txt").exists())
            self.assertEqual((raw / mod.EXPECTED[0]).read_text(), "real")

    def test_synthetic_data_is_never_reported_as_ready(self):
        mod = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw"
            raw.mkdir()
            (raw / "SYNTHETIC.txt").write_text("sintético")
            for name in mod.EXPECTED:
                (raw / name).write_text("sintetico")
            mod.RAW_DIR = raw
            self.assertEqual(mod.main(), 1)


if __name__ == "__main__":
    unittest.main()
