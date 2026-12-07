"""Entregable 4 (Felipe): árbol extendido, poda frente a enumeración exhaustiva y truncado."""
import itertools
import json
import unittest
from tempfile import TemporaryDirectory

from backtracking import (TEMPERATURAS, _vecinos, backtracking, backtracking_regla,
                          cota_superior, enumeracion_exhaustiva, hojas, numero_hojas)
from presupuesto import Corrida, RANURAS, Resultado
from sintetico import OraculoSintetico, generar_instancias, precision_exacta

ORDEN = ("cierre", "formato", "estilo", "estrategia", "rol")
PEQUENO = {r: (0, 1) for r in ORDEN}                  # 2^5 = 32 tuplas
MEDIANO = {r: (0, 1, 2) for r in ORDEN}               # 3^5 = 243 tuplas


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def corrida(self, oraculo, B, nombre="bt"):
        return Corrida(nombre, oraculo, B, self.tmp.name)

    def correr(self, modo, B, opciones=PEQUENO, m=12, semilla=0, lote=4, podar=True):
        datos = generar_instancias(m, opciones=len(next(iter(opciones.values()))), semilla=semilla)
        orac = OraculoSintetico()
        c = self.corrida(orac, B)
        b = backtracking(lambda cfg, lote_: c.evaluar(cfg, lote_, semilla=1), datos, modo,
                         orden_ranuras=ORDEN, orden_opciones=opciones, lote=lote, podar=podar)
        return b, c, datos, orac


class PruebasArbol(Base):
    def test_hojas_unicas_y_temperaturas(self):
        orig = list(hojas(ORDEN, PEQUENO, (0.0,)))
        ext = list(hojas(ORDEN, PEQUENO, TEMPERATURAS))
        self.assertEqual((len(orig), len(ext)), (32, 96))
        firmas = [tuple(h[r] for r in RANURAS) + (h["temperatura"],) for h in ext]
        self.assertEqual(len(set(firmas)), 96)                      # sin hojas repetidas
        self.assertTrue(all(h["temperatura"] == 0.0 for h in orig))
        # Las tres hojas de cada tupla son hermanas y llevan 0.0, 0.3, 0.7 en orden.
        for i in range(0, 96, 3):
            trio = ext[i:i + 3]
            self.assertEqual([h["temperatura"] for h in trio], list(TEMPERATURAS))
            self.assertEqual(len({tuple(h[r] for r in RANURAS) for h in trio}), 1)
        # La temperatura se exporta como float y la configuración tiene las 6 claves.
        self.assertEqual(json.loads(json.dumps(ext[1])),
                         dict(ext[1]))
        self.assertEqual(set(ext[1]), set(RANURAS) | {"temperatura"})

    def test_tamano_del_arbol_completo(self):
        ocho = {r: tuple(range(8)) for r in ORDEN}
        self.assertEqual(sum(1 for _ in hojas(ORDEN, ocho, (0.0,))), 32768)
        self.assertEqual(numero_hojas("original", ORDEN, ocho), 32768)
        self.assertEqual(numero_hojas("temperatura", ORDEN, ocho), 98304)
        self.assertEqual(sum(1 for _ in hojas(ORDEN, ocho, TEMPERATURAS)), 98304)

    def test_cota(self):
        self.assertEqual(cota_superior(3, 8, 10), 0.5)   # 3 aciertos + 2 pendientes
        self.assertEqual(cota_superior(0, 10, 10), 0.0)

    def test_poda_interna_desactivada(self):
        with self.assertRaises(ValueError):
            backtracking(lambda *_: None, [{"id": 0}], usar_poda_interna_heuristica=True)


class PruebasExactitud(Base):
    def test_poda_coincide_con_exhaustiva(self):
        for modo, opciones, semilla, lote in itertools.product(
                ("original", "temperatura"), (PEQUENO, MEDIANO), (0, 1), (1, 4)):
            with self.subTest(modo=modo, k=len(opciones["rol"]), semilla=semilla, lote=lote):
                hojas_tot = (3 if modo == "temperatura" else 1) * len(opciones["rol"]) ** 5
                b, c, datos, _ = self.correr(modo, hojas_tot * 12, opciones, 12, semilla, lote)
                ref = OraculoSintetico()
                (p_ex, cfg_ex), tabla = enumeracion_exhaustiva(
                    lambda cfg, l: ref.evaluar(cfg, l), datos, modo,
                    orden_ranuras=ORDEN, orden_opciones=opciones)
                self.assertEqual(b.estado, "COMPLETA")
                self.assertEqual(b.hojas_visitadas, hojas_tot)
                self.assertAlmostEqual(b.mejor[0], p_ex)
                # El ganador con poda es un óptimo de la tabla exhaustiva.
                self.assertIn(b.mejor[1], [cf for p, cf in tabla if p == p_ex])
                # Contabilidad: cada hoja es completa o abandonada, y la poda no gasta de más.
                self.assertEqual(b.hojas_completas + b.hojas_abandonadas, hojas_tot)
                self.assertEqual(b.instancias_consultadas + b.instancias_ahorradas, hojas_tot * 12)
                self.assertEqual(c.nuevas, b.instancias_consultadas)
                self.assertLessEqual(c.nuevas, hojas_tot * 12)

    def test_ejemplo_del_informe(self):
        # Ejemplo de la sección 1.4 de docs/informe_felipe.md, calculado a mano: 2/3.
        from sintetico import exito
        cfg = {"rol": 6, "estrategia": 2, "formato": 0, "estilo": 6, "cierre": 3, "temperatura": 0.0}
        i1 = {"id": 1, "reglas": [{("cierre", 3), ("cierre", 6)},
                                  {("formato", 0), ("formato", 4), ("rol", 5)}]}
        i2 = {"id": 2, "reglas": [{("rol", 5)}]}
        i3 = {"id": 3, "reglas": [{("estilo", 6), ("estrategia", 1)}, {("rol", 6), ("rol", 2)}]}
        self.assertEqual([exito(x, cfg) for x in (i1, i2, i3)], [(1, None), (0, 0), (1, None)])
        self.assertAlmostEqual(precision_exacta(cfg, [i1, i2, i3]), 2 / 3)

    def test_contrato_a_mano_t0(self):
        b, _, datos, _ = self.correr("original", 10_000)
        self.assertAlmostEqual(b.mejor[0], precision_exacta(b.mejor[1], datos))

    def test_poda_ahorra(self):
        b, *_ = self.correr("original", 10_000, MEDIANO, m=40, lote=1)
        sin, *_ = self.correr("original", 10_000, MEDIANO, m=40, lote=1, podar=False)
        self.assertEqual(b.mejor[0], sin.mejor[0])
        self.assertGreater(b.hojas_abandonadas, 0)
        self.assertLess(b.instancias_consultadas, sin.instancias_consultadas)

    def test_presupuesto_pequeno_trunca(self):
        for modo in ("original", "temperatura"):
            for B in (0, 5, 12, 50):
                with self.subTest(modo=modo, B=B):
                    b, c, *_ = self.correr(modo, B)
                    self.assertEqual(b.estado, "TRUNCADA")
                    self.assertEqual((c.nuevas, c.saldo), (B, 0))
                    # Solo compite una hoja completa: con B < m no hay ganador.
                    self.assertEqual(b.mejor[1] is None, B < 12)
                    self.assertLess(b.hojas_completas, b.hojas_totales)

    def test_solo_la_temperatura_mejora(self):
        # Evaluador cuya única mejora es pasar a t = 0.3: el modo original no la ve.
        def evaluar(cfg, lote):
            ok = cfg["temperatura"] == 0.3
            tr = [] if ok else [{"id": x["id"], "violo": "t", "salida": ""} for x in lote]
            return Resultado(1.0 if ok else 0.0, tr, len(lote))
        datos = [{"id": i} for i in range(4)]
        ext = backtracking(evaluar, datos, "temperatura", orden_ranuras=ORDEN, orden_opciones=PEQUENO)
        ori = backtracking(evaluar, datos, "original", orden_ranuras=ORDEN, orden_opciones=PEQUENO)
        self.assertEqual((ext.mejor[0], ext.mejor[1]["temperatura"]), (1.0, 0.3))
        self.assertEqual((ori.mejor[0], ori.mejor[1]["temperatura"]), (0.0, 0.0))
        self.assertEqual(dict(ori.temperaturas_visitadas), {0.0: 32})
        self.assertEqual(dict(ext.temperaturas_visitadas), {0.0: 32, 0.3: 32, 0.7: 32})


class PruebasReglas(Base):
    """Sustentación individual: las tres reglas de `elegir_opciones` (Felipe)."""

    def regla(self, regla, B, m=12, **kw):
        datos = generar_instancias(m, opciones=3, semilla=0)
        r, bs = backtracking_regla(regla, lambda n, B_: self.corrida(OraculoSintetico(), B_, n),
                                   datos, B=B, orden_ranuras=ORDEN, orden_opciones=MEDIANO,
                                   lote=4, **kw)
        return r, bs, datos

    def precision(self, cfg, datos):
        o = OraculoSintetico()
        return 1 - len(o.evaluar(cfg, datos, semilla=1).trazas) / len(datos)

    def test_sin_regla_mismo_orden_que_la_entrega(self):
        for modo, temps in (("original", (0.0,)), ("temperatura", TEMPERATURAS)):
            visitadas = []
            evaluar = lambda cfg, lote: (visitadas.append(dict(cfg)), Resultado(0.0, [], len(lote)))[1]
            backtracking(evaluar, [{"id": 0}], modo, orden_ranuras=ORDEN, orden_opciones=PEQUENO)
            self.assertEqual(visitadas, list(hojas(ORDEN, PEQUENO, temps)))

    def test_regla2_sigue_dos_opciones_por_categoria(self):
        r, (bt,), _ = self.regla(2, 100_000)
        self.assertEqual(bt.estado, "COMPLETA")
        self.assertEqual(bt.hojas_visitadas, 2 ** 6)                # 2 por categoría, 6 categorías
        por_nivel = {}
        for f in bt.registro:
            for nivel, cat in enumerate(ORDEN + ("temperatura",)):
                clave = tuple(f["config"][c] for c in (ORDEN + ("temperatura",))[:nivel])
                por_nivel.setdefault((nivel, clave), set()).add(f["config"][cat])
        self.assertTrue(all(len(v) == 2 for v in por_nivel.values()))
        # Las dos elegidas son las de mayor cota entre las calculadas para ese nodo.
        self.assertGreater(len(bt.cotas), 0)

    def test_regla3_dos_grupos_con_medio_presupuesto(self):
        r, bts, datos = self.regla(3, 100_000)
        self.assertEqual([bt.grupo for bt in bts], [(0,), (1, 2)])
        self.assertEqual([a["consultas_nuevas"] <= 50_000 for a in r["arboles"]], [True, True])
        for bt in bts:
            self.assertTrue(all(f["config"]["cierre"] in bt.grupo for f in bt.registro))
        # Con saldo suficiente los dos grupos cubren el árbol: se recupera el óptimo.
        (p_ex, _), _ = enumeracion_exhaustiva(lambda cfg, l: OraculoSintetico().evaluar(cfg, l, semilla=1),
                                              datos, "temperatura", orden_ranuras=ORDEN,
                                              orden_opciones=MEDIANO)
        self.assertAlmostEqual(r["mejor_precision"], p_ex)
        self.assertEqual(r["mejor_precision"], max(bt.mejor[0] for bt in bts))

    def test_regla1_acepta_solo_mejoras_hasta_optimo_local(self):
        r, (bt,), datos = self.regla(1, 6_000, reserva=5_000)
        ref = r["refinamiento"]
        self.assertEqual(bt.estado, "TRUNCADA")                      # el árbol respetó la reserva
        self.assertGreaterEqual(r["mejor_precision"], bt.mejor[0])
        previo = bt.mejor[0]
        for f in ref["registro"]:
            if f["acepta"]:
                self.assertGreater(f["precision"], previo)
                previo = f["precision"]
        self.assertNotIn("TRUNCADA", ref["estado"])
        cfg = r["mejor_config"]
        for _, v in _vecinos(cfg, "temperatura", ORDEN, MEDIANO):
            self.assertLessEqual(self.precision(v, datos), r["mejor_precision"])

    def test_reglas_respetan_el_presupuesto(self):
        for regla in (1, 2, 3):
            for B in (0, 7, 30, 200):
                with self.subTest(regla=regla, B=B):
                    r, *_ = self.regla(regla, B)
                    self.assertLessEqual(r["consultas_nuevas"], B)
                    if r["mejor_config"] is not None:
                        self.assertIsNotNone(r["mejor_precision"])


if __name__ == "__main__":
    unittest.main()
