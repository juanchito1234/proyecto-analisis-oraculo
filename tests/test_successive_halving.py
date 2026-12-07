"""Referencia por rondas (Felipe): traza con cuatro candidatos, costo y presupuesto."""
import math
import unittest
from tempfile import TemporaryDirectory

from presupuesto import Corrida, RANURAS, Resultado
from sintetico import OraculoSintetico, generar_instancias
from successive_halving import conjunto_inicial, costo_teorico, successive_halving

DATOS = [{"id": i} for i in range(16)]


class OraculoConocido:
    """Candidato j acierta la instancia i si i < aciertos[j] (precisión conocida)."""
    def __init__(self, aciertos):
        self.aciertos = aciertos
        self.cache = {}
        self.ruta_cache = None

    def evaluar(self, cfg, lote, semilla=1):
        tr = []
        for x in lote:
            self.cache[(cfg["rol"], cfg["temperatura"], x["id"], semilla)] = 1
            if x["id"] % 4 >= self.aciertos[cfg["rol"]]:   # aciertos de cada 4
                tr.append({"id": x["id"], "violo": "r", "salida": ""})
        return Resultado(1 - len(tr) / len(lote), tr, len(lote))


def cand(j):
    return dict.fromkeys(RANURAS, 0) | {"rol": j, "temperatura": 0.0}


class PruebasSH(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def correr(self, aciertos, B, reutilizar=True, n0=2, K=4):
        c = Corrida("sh", OraculoConocido(aciertos), B, self.tmp.name)
        tr = successive_halving(lambda cfg, l: c.evaluar(cfg, l), [cand(j) for j in range(K)],
                                DATOS, n0, reutilizar=reutilizar,
                                consultas=lambda: c.nuevas, saldo=lambda: c.saldo)
        return tr, c

    def test_cuatro_candidatos_con_reutilizacion(self):
        tr, c = self.correr([1, 3, 2, 4], 100)
        r0, r1 = tr.rondas
        self.assertEqual((r0["activos"], r0["n_r"], r0["preguntas_nuevas_por_candidato"]), (4, 2, 2))
        self.assertEqual((r1["activos"], r1["n_r"], r1["preguntas_nuevas_por_candidato"]), (2, 4, 2))
        # Con 2 instancias: precisiones 0.5, 1, 1, 1 -> empate entre 1, 2, 3; desempate por índice.
        self.assertEqual(r0["supervivientes"], [1, 2])
        self.assertEqual(r1["supervivientes"], [1])          # 3/4 frente a 2/4
        self.assertEqual(tr.recomendado["rol"], 1)
        # Costo: suma de activos * nuevas por candidato = gasto real del contador.
        self.assertEqual(sum(f["costo_teorico_ronda"] for f in tr.rondas), 12)
        self.assertEqual(sum(f["consultas_nuevas_ronda"] for f in tr.rondas), 12)
        self.assertEqual((c.nuevas, tr.consultas_nuevas, costo_teorico(4, 2)), (12, 12, 12))
        self.assertEqual(c.aciertos_cache, 4)                # 2 supervivientes reusan 2 cada uno
        self.assertEqual([p["consultas"] for p in tr.puntos_control], [8, 12])
        self.assertEqual(tr.rondas[-1]["saldo"], 88)

    def test_sin_reutilizacion_es_la_formula_del_enunciado(self):
        tr, c = self.correr([1, 3, 2, 4], 100, reutilizar=False)
        self.assertEqual(c.nuevas, 4 * 2 * 2)                # |C| n0 log2|C|
        self.assertEqual(costo_teorico(4, 2, reutilizar=False), 16)

    def test_presupuesto_corta_la_ronda(self):
        tr, c = self.correr([1, 3, 2, 4], 10)
        self.assertEqual(tr.estado, "TRUNCADA")
        completas = [f for f in tr.rondas if f["completa"]]
        parcial = tr.rondas[-1]
        self.assertFalse(parcial["completa"])
        self.assertEqual(sum(f["costo_teorico_ronda"] for f in completas)
                         + parcial["consultas_nuevas_ronda"], c.nuevas)
        self.assertEqual((c.nuevas, c.saldo), (10, 0))
        self.assertEqual(tr.recomendado["rol"], 1)           # líder de la última ronda completa
        self.assertEqual(tr.n_recomendado, 2)

    def test_redondeo_con_k_impar(self):
        tr, _ = self.correr([1, 2, 3, 4, 0], 1000, K=5)
        self.assertEqual([f["activos"] for f in tr.rondas], [5, 3, 2])
        self.assertEqual(tr.recomendado["rol"], 3)

    def test_formulas_cerradas(self):
        for R in range(1, 11):
            K = 2 ** R
            for n0 in (1, 2, 3):
                self.assertEqual(costo_teorico(K, n0, False), K * n0 * R)
                self.assertEqual(costo_teorico(K, n0, True), K * n0 * (R + 1) // 2)

    def test_conjunto_inicial_reproducible(self):
        from backtracking import hojas, ORDEN_RANURAS, ORDEN_OPCIONES
        esp = list(hojas(ORDEN_RANURAS, ORDEN_OPCIONES))
        self.assertEqual(conjunto_inicial(esp, 8, 0), conjunto_inicial(esp, 8, 0))
        self.assertNotEqual(conjunto_inicial(esp, 8, 0), conjunto_inicial(esp, 8, 1))

    def test_sintetico_gasto_igual_formula(self):
        datos = generar_instancias(64, semilla=3)
        for K in (4, 16, 64):
            with self.subTest(K=K):
                from backtracking import hojas
                esp = list(hojas())
                c = Corrida("sh", OraculoSintetico(), 10 ** 6, self.tmp.name)
                tr = successive_halving(lambda cfg, l: c.evaluar(cfg, l),
                                        conjunto_inicial(esp, K, 0), datos, 2,
                                        consultas=lambda: c.nuevas)
                self.assertEqual(c.nuevas, costo_teorico(K, 2, m=64))
                self.assertEqual(len(tr.rondas), int(math.log2(K)))


if __name__ == "__main__":
    unittest.main()
