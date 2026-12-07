"""Ejecuta sin GPU las celdas nuevas de Felipe con un oráculo sintético y el contador común."""
import io
import json
import os
import re
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import pandas  # noqa: F401  (se importa antes de patch.dict: numpy no admite recarga)

from backtracking import hojas
from presupuesto import Corrida, PresupuestoAgotado
from sintetico import OraculoSintetico, generar_instancias

RAIZ = Path(__file__).resolve().parents[1]


def celdas(nombre):
    nb = json.loads((RAIZ / "notebooks" / nombre).read_text(encoding="utf-8"))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def buscar(fuentes, inicio):
    return next(s for s in fuentes if s.startswith(inicio))


class PruebasNotebooks(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd = os.getcwd()
        os.chdir(self.tmp.name)                         # resultados/ se escribe aquí
        self.addCleanup(os.chdir, self.cwd)
        self.modulos = {"ayudas": SimpleNamespace(curva=lambda _: None)}

    def entorno(self, B, m=24):
        return dict(B_COMUN=B, busqueda=generar_instancias(m, semilla=0), oraculo=OraculoSintetico(validacion=generar_instancias(10, semilla=9)),
                    PresupuestoAgotado=PresupuestoAgotado, display=lambda _: None,
                    Corrida=lambda nombre, o, B, d="resultados/presupuesto": Corrida(nombre, o, B, d),
                    espacio=lambda: list(hojas()))

    def ejecutar(self, fuentes, env):
        with patch.dict(sys.modules, self.modulos), redirect_stdout(io.StringIO()) as out:
            for s in fuentes:
                exec(compile(s, "celda", "exec"), env)
        return out.getvalue()

    def test_backtracking_original_temperatura_y_verificacion(self):
        f = celdas("backtracking_poda.ipynb")
        env = self.entorno(B=200)
        salida = self.ejecutar([buscar(f, "corrida = Corrida("), buscar(f, "import json"),
                                buscar(f, "from tempfile import")], env)
        comp = json.loads(Path("resultados/felipe/comparacion_gpu.json").read_text(encoding="utf-8"))
        for modo in ("original", "temperatura"):
            r = comp[modo]
            self.assertEqual((r["estado"], r["consultas_nuevas"]), ("TRUNCADA", 200))
            self.assertIsNotNone(r["mejor_config"])
        self.assertEqual(set(comp["original"]["temperaturas_visitadas"]), {"0.0"})
        self.assertEqual(set(comp["temperatura"]["temperaturas_visitadas"]), {"0.0", "0.3", "0.7"})
        self.assertEqual(salida.count("coincide"), 2)
        self.assertEqual(salida.count("no comparable (truncado)"), 2)

    def test_successive_halving_gpu_y_ensayo(self):
        f = celdas("successive_halving.ipynb")
        env = self.entorno(B=1500, m=100)
        salida = self.ejecutar([buscar(f, "from tempfile import"), buscar(f, "corrida = Corrida("),
                                buscar(f, "if mejor is not None")], env)
        traza = json.loads(Path("resultados/felipe/sh_traza.json").read_text(encoding="utf-8"))
        self.assertEqual((traza["estado"], traza["consultas_nuevas"]), ("COMPLETA", 968))
        self.assertEqual([r["n_r"] for r in traza["rondas"]], [2, 4, 8, 16, 32, 64, 100])
        self.assertIn("B=10: TRUNCADA", salida)


    def test_sustentacion_tres_reglas(self):
        celda = buscar(celdas("backtracking_poda.ipynb"), "REGLA = ")
        for regla in (1, 2, 3):
            with self.subTest(regla=regla):
                env = self.entorno(B=900, m=24)
                fuente = re.sub(r"^REGLA = \d", f"REGLA = {regla}", celda, count=1)
                fuente = re.sub(r"^B_REGLA = .*$", "B_REGLA = B_COMUN", fuente, count=1, flags=re.M)
                salida = self.ejecutar([fuente], env)
                r = json.loads(Path(f"resultados/felipe/regla_{regla}.json").read_text(encoding="utf-8"))
                self.assertEqual((r["regla"], r["modo"], r["m"]), (regla, "temperatura", 24))
                self.assertLessEqual(r["consultas_nuevas"], 900)
                self.assertIsNotNone(r["mejor_config"])
                self.assertIn(f"regla {regla} · B = 900", salida)
                self.assertIn("configuración elegida", salida)
                self.assertEqual(len(r["arboles"]), 2 if regla == 3 else 1)


if __name__ == "__main__":
    unittest.main()
