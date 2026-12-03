"""Pruebas de tools/release/package.py (sin datos del juego): la verificacion del paquete publico debe rechazar lo prohibido."""
import hashlib
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "release"))
import package as pk  # noqa: E402

DISC = b"contenido de un archivo del disco (inventado)"
HASHES = {hashlib.sha256(DISC).hexdigest()}


def problems(extra):
    entries = {"README.md": b"hola\n", "launcher.exe": b"MZ\x00\x01", "tools/iso/extract.py": b"pass\n"}
    entries.update(extra)
    return pk.check_entries(entries, HASHES, "fulano")


class Check(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(problems({}), [])

    def test_empty(self):
        self.assertTrue(pk.check_entries({}, HASHES, "fulano"))

    def test_forbidden_extension_and_names(self):
        for name in ("juego.iso", "mod.IRX", "SLES_532.01", "SYSTEM.CNF", "ps2run.exe", "card.ps2", "shot.ppm"):
            self.assertTrue(problems({name: b"x"}), name)

    def test_forbidden_folder(self):
        self.assertTrue(problems({"generated/unit_0000.cpp": b"x"}))
        self.assertTrue(problems({".claude/agents/runner.md": b"x"}))

    def test_disc_file_by_hash_even_renamed(self):
        self.assertTrue(any("sha256" in m for m in problems({"docs/inocente.txt": DISC})))

    def test_unlisted_program(self):
        self.assertTrue(any("fuera de la lista" in m for m in problems({"otro.dat": b"MZ\x00"})))
        self.assertTrue(any("fuera de la lista" in m for m in problems({"tool": b"\x7fELF\x00"})))

    def test_personal_path_in_text_and_binary(self):
        self.assertTrue(any("usuario" in m for m in problems({"docs/a.md": b"C:\\Users\\fulano\\x"})))
        self.assertTrue(any("usuario" in m for m in problems({"launcher.exe": b"MZ\x00C:/Users/Fulano/y"})))
        self.assertEqual(problems({"docs/a.md": b"C:/Users/fulanito/x"}), [])

    def test_binary_disguised_as_text(self):
        self.assertTrue(any("control" in m for m in problems({"docs/a.md": b"a\x00b"})))

    def test_only_the_closed_list(self):
        allowed = {"README.md", "launcher.exe", "tools/iso/extract.py"}
        entries = {"README.md": b"x", "unit_0000.cpp": b"x"}
        self.assertTrue(any("lista del paquete" in m for m in pk.check_entries(entries, HASHES, "fulano", allowed)))

    def test_renamed_big_program(self):
        self.assertTrue(any("grande" in m for m in problems({"launcher.exe": b"MZ" + b"\0" * pk.MAX_PROGRAM})))

    def test_personal_path_in_utf16_and_email(self):
        self.assertTrue(any("usuario" in m for m in problems({"launcher.exe": b"MZ" + "C:\\Users\\fulano\\x".encode("utf-16-le")})))
        entries = {"docs/a.md": b"mail: a@b.example"}
        self.assertTrue(any("correo" in m for m in pk.check_entries(entries, HASHES, "fulano", None, "a@b.example")))

    def test_disc_hashes_come_from_the_manifest_and_cannot_be_empty(self):
        self.assertGreater(len(pk.disc_hashes(ROOT)), 10)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "config").mkdir()
            (Path(d) / "config" / "manifest.sha256").write_text("formato distinto\n", encoding="utf-8")
            (Path(d) / "config" / "reference.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                pk.disc_hashes(Path(d))

    def test_zip_with_repeated_names(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "p.zip"
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                with zipfile.ZipFile(path, "w") as z:
                    z.writestr("README.md", b"a")
                    z.writestr("README.md", b"b")
            with self.assertRaises(ValueError):
                pk.read_zip(path)

    def test_launcher_source_is_all_there(self):
        listed = {p.relative_to(ROOT).as_posix() for p in (ROOT / "launcher").rglob("*") if p.suffix in (".cpp", ".h", ".txt")}
        self.assertEqual(listed, {f for f in pk.SOURCE if f.startswith("launcher/")})

    def test_series_lists_only_active_patches_and_they_exist(self):
        files = pk.series_files(ROOT)
        self.assertIn("patches/ps2-native-recomp/smooth-fps.patch", files)
        for f in files + pk.FILES + pk.SOURCE:
            self.assertTrue((ROOT / f).is_file(), f)

    def test_sdl2_license_comes_from_the_header(self):
        with tempfile.TemporaryDirectory() as d:
            header = Path(d) / "include" / "SDL2" / "SDL.h"
            header.parent.mkdir(parents=True)
            header.write_text("/*\n  Simple DirectMedia Layer\n  use it freely\n*/\nint x;\n", encoding="utf-8")
            self.assertIn("freely", pk.sdl2_license(Path(d)))
            header.write_text("int x;\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                pk.sdl2_license(Path(d))

    def test_without_git_there_is_no_email(self):
        with mock.patch.object(pk.subprocess, "run", side_effect=FileNotFoundError("git")):
            self.assertEqual(pk.git_email(ROOT), "")

    def test_check_of_a_zip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "p.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("ps2run.exe", b"MZ")
            self.assertEqual(pk.main(["--check", str(path)]), 1)


if __name__ == "__main__":
    unittest.main()
