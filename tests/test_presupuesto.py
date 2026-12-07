"""Pruebas reproducibles de presupuesto y de las celdas de búsqueda, sin GPU."""
import io
import itertools
import json
import os
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from presupuesto import Corrida, PresupuestoAgotado, RANURAS, Resultado

RAIZ = Path(__file__).resolve().parents[1]
CFG = dict.fromkeys(RANURAS, 0) | {"temperatura": 0.0}
DATOS = [{"id": i} for i in range(12)]


class OraculoPrueba:
    """Cuenta independientemente las generaciones solicitadas por cada llamada."""
    def __init__(self):
        self.cache = {}
        self.generaciones = []
        self.lote = 2

    def evaluar(self, cfg, lote, semilla=1):
        fallos = []
        for x in lote:
            clave = (tuple(sorted(cfg.items())), x["id"], semilla)
            if clave not in self.cache:
                self.generaciones.append(clave)
                self.cache[clave] = x["id"] % 2
            if not self.cache[clave]:
                fallos.append({"id": x["id"], "violo": "regla", "salida": ""})
        return Resultado(1-len(fallos)/len(lote), fallos, len(lote))

    def validar(self, cfg, n=None, semilla=1):
        return self.evaluar(cfg, DATOS[:n], semilla)


class PruebasPresupuesto(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.oracle = OraculoPrueba()

    def corrida(self, b):
        return Corrida("prueba", self.oracle, b, self.tmp.name)

    def test_cero(self):
        c = self.corrida(0)
        with self.assertRaises(PresupuestoAgotado):
            c.evaluar(CFG, DATOS)
        self.assertFalse(self.oracle.generaciones)
        self.assertIsNone(json.loads(c.ruta.read_text())["mejor"])

    def test_unidad_y_repeticion(self):
        c = self.corrida(1)
        with self.assertRaises(PresupuestoAgotado):
            c.evaluar(CFG, DATOS)
        self.assertEqual(c.evaluar(CFG, DATOS[:1]).n, 1)
        self.assertEqual((len(self.oracle.generaciones), c.saldo, c.aciertos_cache), (1, 0, 1))

    def test_lote_parcial_devuelve_solo_las_filas_resueltas(self):
        c = self.corrida(1)
        parcial = c.evaluar(CFG, DATOS, permitir_parcial=True)
        self.assertEqual(parcial.n, 1)
        repetida = c.evaluar(CFG, DATOS[:1])
        self.assertEqual(parcial, repetida)
        vacia = c.evaluar(CFG, DATOS[1:2], permitir_parcial=True)
        self.assertEqual((vacia.n, vacia.precision, vacia.trazas), (0, 0.0, []))
        self.assertEqual((c.saldo, c.nuevas, c.aciertos_cache), (0, 1, 1))

    def test_diez_claves_y_aislamiento(self):
        c = self.corrida(30)
        c.evaluar(CFG, DATOS[:10])
        r = c.evaluar(CFG, [DATOS[9], DATOS[10], DATOS[10]])
        self.assertEqual((c.nuevas, c.aciertos_cache, len(r.trazas)), (11, 2, 2))
        for campo in (*RANURAS, "temperatura"):
            c.evaluar(CFG | {campo: 0.3 if campo=="temperatura" else 1}, DATOS[:1])
        c.evaluar(CFG, DATOS[:1], semilla=2)
        otra = self.corrida(30)
        otra.evaluar(CFG, DATOS[:1])
        self.assertEqual((c.nuevas, otra.nuevas, len(self.oracle.generaciones)), (18, 1, 19))
        c.validar(CFG, 2)
        c.validar(CFG, 2)
        resumen = json.loads(c.ruta.read_text(encoding="utf-8"))
        self.assertEqual(resumen["validacion"], {"consultas_nuevas": 2, "aciertos_cache": 2})
        self.assertEqual(c.saldo, 12)

    def test_tres_busquedas(self):
        # Ejecuta las celdas originales con la misma interfaz y compara con un contador externo.
        configs = [dict(zip(RANURAS, v), temperatura=0.0)
                   for v in itertools.product(range(2), repeat=5)]
        modulos = {"ayudas": SimpleNamespace(curva=lambda _: None),
                   "pandas": SimpleNamespace(DataFrame=list)}
        for metodo in ("backtracking_poda","descenso_coordenadas","genetico"):
            nb = json.loads((RAIZ/"notebooks"/f"{metodo}.ipynb").read_text(encoding="utf-8"))
            fuentes = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
            celda = next(fuente for fuente in fuentes if "corrida = Corrida(" in fuente)
            for b in (0, 1, 13, 25):
                with self.subTest(metodo=metodo, B=b):
                    oracle = OraculoPrueba()
                    entorno = dict(B_COMUN=b, busqueda=DATOS, CONFIGS=configs, oraculo=oracle,
                                   PresupuestoAgotado=PresupuestoAgotado, display=lambda _: None,
                                   EXPERIMENTO="presupuesto_comun", MODO="sintetico",
                                   RAIZ=Path(self.tmp.name), curva=modulos["ayudas"].curva,
                                   Corrida=lambda m, o, B, directorio=None: Corrida(m, o, B, self.tmp.name))
                    with patch.dict(sys.modules, modulos), redirect_stdout(io.StringIO()):
                        exec(compile(celda, metodo, "exec"), entorno)
                    c=entorno["corrida"]
                    resumen=json.loads(c.ruta.read_text(encoding="utf-8"))
                    self.assertEqual((c.nuevas, len(oracle.generaciones), c.saldo), (b, b, 0))
                    self.assertEqual(resumen["motivo_parada"], "presupuesto agotado")
                    self.assertEqual(resumen["mejor"] is None, b < len(DATOS))
