"""Ninguna cabecera del launcher puede llamarse como una de Windows: con -I launcher/src la nuestra tapa a la del sistema (GCC de MSYS2:
pthread.h incluye <process.h>, y el CI no compilaba)."""
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "launcher" / "src"
SYSTEM = {"process.h", "io.h", "direct.h", "signal.h", "time.h", "memory.h", "string.h", "stdio.h", "stdlib.h", "errno.h", "assert.h",
          "pthread.h", "sched.h", "semaphore.h", "unistd.h", "windows.h", "config.h", "math.h", "locale.h", "search.h", "conio.h"}


class Headers(unittest.TestCase):
    def test_no_header_shadows_a_system_one(self):
        names = {p.name.lower() for p in SRC.glob("*.h")}
        self.assertTrue(names)
        self.assertEqual(names & SYSTEM, set())


if __name__ == "__main__":
    unittest.main()
