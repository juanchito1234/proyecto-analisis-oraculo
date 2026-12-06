import unittest
from random import Random
from types import SimpleNamespace
from unittest.mock import patch

from algoritmos_busqueda import (
    ParametrosGenetico, Presupuesto, cruzar, descenso_referencia, genetico,
    halving_referencia, mutar, reparto,
)
from experimentos_oraculo import fabrica_real, particiones


def lote(n):
    return [{"id": i} for i in range(n)]


def evaluar(cfg, filas, semilla):
    return [int(cfg["rol"] > 0) for _ in filas], []


class PruebasExperimentosOraculo(unittest.TestCase):
    def test_limite_y_reutilizacion(self):
        genes = (0,) * 5
        cero = Presupuesto(evaluar, 0)
        self.assertEqual(cero.consultar(genes, lote(3))["n"], 0)
        contador = Presupuesto(evaluar, 1)
        self.assertEqual(contador.consultar(genes, lote(3))["n"], 1)
        self.assertEqual(contador.consultar(genes, lote(3))["n"], 1)
        self.assertEqual(contador.consultar((1, 0, 0, 0, 0), lote(3))["n"], 0)
        self.assertEqual(contador.resumen(), {"B": 1, "consultas": 1, "cache": 1,
                                              "saldo": 0, "semilla": 1})

    def test_ucb_inicia_todos_y_actualiza_media(self):
        brazos = [(0,) * 5, (1,) * 5]

        def conocida(cfg, filas, semilla):
            return [int(cfg["rol"] == 1 and fila["id"] != 1) for fila in filas], []

        ucb = reparto(brazos, lote(10), Presupuesto(conocida, 8))
        uniforme = reparto(brazos, lote(10), Presupuesto(conocida, 8), uniforme=True)
        self.assertEqual([(x["brazo"], x["n"], x["media"]) for x in ucb["traza"][:3]],
                         [(0, 1, 0.0), (1, 1, 1.0), (1, 2, 0.5)])
        self.assertEqual(ucb["ganador"], 1)
        self.assertEqual([x["n"] for x in uniforme["brazos"]], [4, 4])
        for corrida in (ucb, uniforme):
            self.assertEqual(sum(x["n"] for x in corrida["brazos"]), 8)
            self.assertEqual(len({(x["brazo"], x["id"], x["semilla"]) for x in corrida["traza"]}), 8)
            self.assertEqual(corrida["cache"], 0)
        saturado = reparto(brazos, lote(4), Presupuesto(conocida, 8))
        self.assertEqual([x["n"] for x in saturado["brazos"]], [4, 4])

    def test_cruce_y_mutacion_controlados(self):
        a, b = (0, 1, 2, 3, 4), (7, 6, 5, 4, 3)
        rng = Random(0)
        self.assertEqual(cruzar(a, b, rng), (7, 6, 2, 4, 3))
        with patch.object(rng, "random", side_effect=[0.9, 0.9, 0.1, 0.9, 0.9]):
            with patch.object(rng, "randrange", return_value=7) as opcion:
                self.assertEqual(mutar(a, 0.2, rng), (0, 1, 7, 3, 4))
                opcion.assert_called_once_with(8)

    def test_elite_y_duplicados(self):
        poblacion = [(0,) * 5, (1,) * 5, (2,) * 5]
        parametros = ParametrosGenetico(poblacion=3, elite=1, generaciones=2)
        with patch("algoritmos_busqueda.mutar", return_value=poblacion[1]):
            salida = genetico(Presupuesto(evaluar, 20), lote(2), poblacion,
                              parametros=parametros)
        primero, segundo = salida["traza"]
        self.assertEqual(segundo["poblacion"][0], primero["mejor"])
        self.assertEqual([segundo["nuevos"], segundo["repetidos"], salida["cache"]], [0, 3, 6])
        self.assertEqual(salida["consultas"], 6)

    def test_parcial_no_reemplaza_al_mejor_completo(self):
        inicial = (0,) * 5
        poblacion = [inicial, (1,) * 5, (2,) * 5]
        parametros = ParametrosGenetico(poblacion=3, elite=1)
        salida = genetico(Presupuesto(evaluar, 3), lote(2), poblacion, [1, 2, 3],
                          parametros=parametros)
        self.assertEqual(salida["traza"][0]["evaluacion_parcial"]["n"], 1)
        self.assertEqual(salida["config"]["rol"], 0)
        self.assertEqual(salida["parada"], "presupuesto")
        self.assertIsNone(salida["puntos"][0]["config"])
        self.assertEqual(salida["puntos"][1]["config"], salida["config"])
        salida = genetico(Presupuesto(evaluar, 1), lote(2), poblacion, parametros=parametros)
        self.assertIsNone(salida["config"])
        ref = descenso_referencia(Presupuesto(evaluar, 3), lote(2), inicial)
        self.assertEqual(ref["config"]["rol"], 0)

    def test_halving_cobra_solo_prefijos_nuevos(self):
        candidatos = [(i, 0, 0, 0, 0) for i in range(4)]
        salida = halving_referencia(Presupuesto(evaluar, 20), lote(4), candidatos, [1, 2, 4])
        self.assertEqual([x["config"]["rol"] for x in salida["traza"][1]["candidatos"]], [1, 2])
        self.assertEqual(salida["config"]["rol"], 1)
        self.assertEqual((salida["consultas"], salida["cache"]), (8, 4))
        parcial = halving_referencia(Presupuesto(evaluar, 5), lote(4), candidatos, [1, 3])
        self.assertEqual(parcial["parada"], "presupuesto")
        self.assertIsNone(parcial["traza"][1]["supervivientes"])
        self.assertEqual(parcial["busqueda"]["n"], 1)

    def test_particiones(self):
        busqueda, seguimiento, validacion = particiones()
        self.assertEqual([len(x) for x in (busqueda, seguimiento, validacion)], [100, 30, 57])
        self.assertEqual({x["split"] for x in busqueda}, {"busqueda"})
        self.assertEqual({x["split"] for x in seguimiento + validacion}, {"validacion"})

    def test_adaptador_respeta_fallos_del_oraculo_y_aisla_cache(self):
        llamadas, rutas = [], []

        class OraculoFalso:
            def __init__(self, modelo, busqueda, validacion, *, cache, **kwargs):
                rutas.append(cache)

            def evaluar(self, cfg, filas, *, semilla, desc):
                llamadas.append((filas, semilla))
                return SimpleNamespace(n=len(filas), trazas=[
                    {"id": x["id"], "violo": "regla:falsa", "salida": "ejemplo"}
                    for x in filas if x["id"] == 1])

        modulos = {
            "ayudas": SimpleNamespace(cargar_modelo=lambda alias: alias),
            "oraculo": SimpleNamespace(Oraculo=OraculoFalso),
        }
        with patch.dict("sys.modules", modulos):
            crear = fabrica_real(lote(3), [], ".")
        uno, dos = crear(3), crear(3)
        self.assertNotEqual(rutas[0], rutas[1])
        genes = (0,) * 5
        self.assertEqual(uno.consultar(genes, lote(3))["aciertos"], 2)
        self.assertEqual(uno.consultar(genes, lote(3))["aciertos"], 2)
        self.assertEqual(len(llamadas), 1)
        self.assertEqual(uno.fallos[0]["id"], 1)
        self.assertEqual(dos.nuevas, 0)


if __name__ == "__main__":
    unittest.main()
