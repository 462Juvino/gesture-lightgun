import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from gesture_lightgun import updater


class FakeResp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


class TestUpdater(unittest.TestCase):
    def test_parse_e_compara(self):
        self.assertEqual(updater.parse_version('__version__ = "0.13.0"'),
                         (0, 13, 0))
        self.assertTrue(updater.is_newer((0, 14, 0), (0, 13, 0)))
        self.assertFalse(updater.is_newer((0, 13, 0), (0, 13, 0)))
        self.assertFalse(updater.is_newer((0, 9), (0, 13, 0)))

    def test_offline_nao_trava(self):
        def boom(*a, **k):
            raise OSError("sem internet")
        self.assertIsNone(updater.fetch_remote_version(opener=boom))
        self.assertFalse(updater.maybe_update(fetch=lambda: None))

    def test_depois_nao_atualiza(self):
        self.assertFalse(updater.maybe_update(
            fetch=lambda: "99.0.0", ask=lambda r: False,
            apply=lambda: self.fail("não devia aplicar")))

    def test_atualizar_agora_aplica_e_reinicia(self):
        calls = []
        self.assertTrue(updater.maybe_update(
            argv=["--dry-run"], fetch=lambda: "99.0.0",
            ask=lambda r: True,
            apply=lambda: calls.append("apply") or True,
            do_restart=lambda a: calls.append(a)))
        self.assertEqual(calls, ["apply", ["--dry-run"]])

    def test_skip_env(self):
        with mock.patch.dict(os.environ, {updater.SKIP_ENV: "1"}):
            self.assertFalse(updater.maybe_update(
                fetch=lambda: self.fail("não devia checar")))

    def test_zip_preserva_config(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("gesture-lightgun-main/README.md", "novo")
            zf.writestr("gesture-lightgun-main/config.json", "NAO")
            zf.writestr("gesture-lightgun-main/gesture_lightgun/x.py",
                        "x=1")
        data = buf.getvalue()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config.json").write_text("meu")
            ok = updater.apply_update(
                root=root,
                opener=lambda *a, **k: FakeResp(data),
                runner=lambda *a, **k: mock.Mock(returncode=0))
            self.assertTrue(ok)
            self.assertEqual((root / "README.md").read_text(), "novo")
            self.assertEqual((root / "config.json").read_text(), "meu")
            self.assertTrue(
                (root / "gesture_lightgun" / "x.py").exists())


if __name__ == "__main__":
    unittest.main()
