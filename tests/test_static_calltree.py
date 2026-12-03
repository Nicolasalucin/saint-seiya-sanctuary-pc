"""Prueba de tools/re/static_calltree.py con un C++ generado SINTÉTICO (sin datos del juego).

Reproduce a mano lo que se comprobó leyendo `FUN_0031E630` en el código real: el destino de cada llamada sale del `c.pc = 0x…` de
reserva, las filas `entry_*` de functions.csv no le roban las líneas a su función, y los saltos indirectos y hacia atrás se cuentan.

Correr:  python -m unittest tests.test_static_calltree -v     (desde la raíz del repo)
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools" / "re" / "static_calltree.py"

# Forma de las líneas que emite el recompilador (copiada de unit_0087.cpp)
CALL = ("    {{ c.r[31].sd[0] = static_cast<std::int32_t>(0x{ret:08X}u); if (depth < kMaxDepth) unit_0001(c, 5u, depth + 1u); "
        "else {{ c.pc = 0x{dst:08X}u; return; }} if (c.pc != 0x{ret:08X}u) [[unlikely]] return; }}\n")

UNIT = (
    "L_00001000:\n"
    "    c.budget -= 2;\n"
    + CALL.format(ret=0x1008, dst=0x2000)
    + "L_00001008:\n"
    "    c.budget -= 2;\n"
    + CALL.format(ret=0x1018, dst=0x2000)       # segunda llamada al mismo destino: cuenta dos llamadas, un destino
    + "L_00001010:\n"
    "    { const bool t = c.r[4].d[0] == 0ull; if (t) { goto L_00001000; } }\n"   # salto hacia atrás
    "L_00001018:\n"
    "    [[clang::musttail]] return dispatch(c, 0u, depth);\n"                    # salto indirecto
    "L_00002000:\n"
    "    c.budget -= 1;\n"
    "    { const std::uint32_t t = c.r[31].w[0];  c.pc = t; return; }\n"
)


class StaticCalltree(unittest.TestCase):
    def run_tool(self, funcs: str, *extra: str) -> str:
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "gen").mkdir()
            (d / "gen" / "unit_0000.cpp").write_text(UNIT, encoding="utf-8")
            (d / "functions.csv").write_text(funcs, encoding="utf-8")
            out = subprocess.run(
                [sys.executable, "-I", str(TOOL), "--gen", str(d / "gen"), "--funcs", str(d / "functions.csv"), "--root", "0x1000", *extra],
                capture_output=True, text=True, check=True)
            return out.stdout

    def test_destinos_y_conteos(self):
        out = self.run_tool("FUN_1000,0x1000,0x1020,32\nFUN_2000,0x2000,0x2010,16\n")
        # dos llamadas, un destino distinto, un salto indirecto y uno hacia atrás en la raíz
        self.assertIn("FUN_1000 tam=32", out)
        self.assertIn("llamadas=2 indirectos=1 atras=1", out)
        self.assertIn("0x00002000 FUN_2000", out)
        self.assertIn("alcance estatico por llamadas directas: 2 funciones, 48 bytes, 1 saltos indirectos sin seguir", out)

    def test_filas_entry_no_roban_lineas(self):
        # `entry_1008` está contenida dentro de FUN_1000: sin la regla de dueño completo la función perdería sus llamadas
        out = self.run_tool("FUN_1000,0x1000,0x1020,32\nentry_1008,0x1008,0x1020,24\nFUN_2000,0x2000,0x2010,16\n")
        self.assertIn("llamadas=2 indirectos=1 atras=1", out)
        self.assertNotIn("entry_1008 tam", out)

    def test_cruce_con_entry_heat(self):
        with tempfile.TemporaryDirectory() as d:
            heat = Path(d) / "heat.txt"
            heat.write_text("# top\n00002000  1.00 10 5 123.4 0.0 0.0\n", encoding="utf-8")
            out = self.run_tool("FUN_1000,0x1000,0x1020,32\nFUN_2000,0x2000,0x2010,16\n", "--heat", str(heat))
        self.assertIn("ENTRY-HEAT 123.4 ms (10 entradas)", out)


if __name__ == "__main__":
    unittest.main()
