"""Pruebas de tools/launcher/fetch_imgui.py con un zip sintetico (sin red y sin bajar ImGui)."""
import hashlib
import importlib.util
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("fetch_imgui", Path(__file__).resolve().parents[1] / "tools" / "launcher" / "fetch_imgui.py")
fi = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(fi)


def fake_zip(skip=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in fi.NEEDED:
            if name != skip:
                z.writestr("imgui-1.0/" + name, "contenido de " + name)
        z.writestr("imgui-1.0/otro.txt", "no se extrae")
    return buf.getvalue()


class FetchImguiTests(unittest.TestCase):
    def test_sha_ok_and_mismatch(self):
        data = b"hola"
        fi.check_sha(data, hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):
            fi.check_sha(data, "0" * 64)

    def test_pinned_sha_is_a_real_hash(self):
        self.assertEqual(len(fi.SHA256), 64)
        int(fi.SHA256, 16)

    def test_extract_only_needed(self):
        with tempfile.TemporaryDirectory() as d:
            n = fi.extract_needed(fake_zip(), Path(d))
            self.assertEqual(n, len(fi.NEEDED))
            self.assertTrue((Path(d) / "backends" / "imgui_impl_sdl2.cpp").is_file())
            self.assertFalse((Path(d) / "otro.txt").exists())

    def test_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                fi.extract_needed(fake_zip(skip="imgui.h"), Path(d))


if __name__ == "__main__":
    unittest.main()
