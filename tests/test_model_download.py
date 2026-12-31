import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gesture_lightgun import model_download as md


class Resp(io.BytesIO):
    headers = {"Content-Length": "200000"}
    def __enter__(self): return self
    def __exit__(self, *a): self.close()


class TestModelDownload(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        patcher = mock.patch.object(md, "cache_dir", lambda: self.dir)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_download_e_cache(self):
        calls = []
        def opener(url, timeout=0):
            calls.append(url)
            return Resp(b"x" * 200_000)
        p = md.ensure_model(opener=opener, log=lambda *a, **k: None)
        self.assertEqual(p, self.dir / md.MODEL_NAME)
        def boom(*a, **k): raise AssertionError("baixou de novo")
        self.assertEqual(md.ensure_model(opener=boom, log=lambda *a, **k: None), p)
        self.assertEqual(len(calls), 1)

    def test_retry_depois_sucesso(self):
        n = [0]
        def opener(url, timeout=0):
            n[0] += 1
            if n[0] < 3:
                raise OSError("sem rede")
            return Resp(b"y" * 200_000)
        p = md.ensure_model(opener=opener, sleep=lambda s: None,
                            log=lambda *a, **k: None)
        self.assertTrue(p.exists())
        self.assertEqual(n[0], 3)

    def test_offline_mensagem_clara(self):
        def opener(url, timeout=0):
            raise OSError("offline")
        with self.assertRaises(RuntimeError) as ctx:
            md.ensure_model(opener=opener, retries=2, sleep=lambda s: None,
                            log=lambda *a, **k: None)
        self.assertIn("internet", str(ctx.exception))
        self.assertFalse((self.dir / (md.MODEL_NAME + ".part")).exists())


if __name__ == "__main__":
    unittest.main()
