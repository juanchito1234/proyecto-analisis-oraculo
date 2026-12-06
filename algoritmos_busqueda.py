"""Búsquedas a temperatura fija y contrato de evaluación por instancia."""

from dataclasses import dataclass
from itertools import product
from math import log, sqrt
from random import Random

RANURAS = ("rol", "estrategia", "formato", "estilo", "cierre")


def config(genes):
    return dict(zip(RANURAS, genes), temperatura=0.0)


def espacio_fijo():
    return product(range(8), repeat=len(RANURAS))


class Presupuesto:
    """Contador provisional. El evaluador recibe configuración, lote y semilla.

    Debe devolver una recompensa binaria por fila en el mismo orden y usar
    una caché del oráculo inicialmente vacía y exclusiva de esta corrida.
    """

    def __init__(self, evaluar, limite, semilla=1):
        if limite < 0:
            raise ValueError("El presupuesto debe ser no negativo.")
        self.evaluar = evaluar
        self.limite = limite
        self.semilla = semilla
        self.nuevas = 0
        self.reusadas = 0
        self.cache = {}
        self.fallos = []

    @property
    def saldo(self):
        return self.limite - self.nuevas

    def consultar(self, genes, lote):
        ids = [fila["id"] for fila in lote]
        if len(set(ids)) != len(ids):
            raise ValueError("El lote debe tener identificadores únicos.")
        clave = (*genes, 0.0, self.semilla)
        pendientes = []
        for fila in lote:
            if (*clave, fila["id"]) in self.cache:
                self.reusadas += 1
            elif len(pendientes) < self.saldo:
                pendientes.append(fila)
        if pendientes:
            self.nuevas += len(pendientes)
            recompensas, fallos = self.evaluar(config(genes), pendientes, self.semilla)
            if len(recompensas) != len(pendientes) or any(r not in (0, 1) for r in recompensas):
                raise ValueError("Se necesita una recompensa 0/1 por generación.")
            for fila, recompensa in zip(pendientes, recompensas):
                self.cache[(*clave, fila["id"])] = recompensa
            self.fallos.extend({"config": config(genes), **fallo} for fallo in fallos)
        valores = [self.cache[(*clave, id_)] for id_ in ids if (*clave, id_) in self.cache]
        return {"aciertos": sum(valores), "n": len(valores), "solicitadas": len(lote)}

    def resumen(self):
        return {"B": self.limite, "consultas": self.nuevas, "cache": self.reusadas,
                "saldo": self.saldo, "semilla": self.semilla}


def reparto(brazos, instancias, contador, uniforme=False):
    k, b = len(brazos), contador.limite
    if not k or len(set(brazos)) != k or b <= k or b % k:
        raise ValueError("Use brazos distintos y un B múltiplo de K mayor que K.")
    ids = [fila["id"] for fila in instancias]
    if len(set(ids)) != len(ids) or len(ids) < b // k or contador.nuevas or contador.cache:
        raise ValueError("Se necesita un lote único suficiente y un contador nuevo.")
    n, aciertos, traza = [0] * k, [0] * k, []

    for t in range(b):
        if uniforme or t < k:
            brazo = t % k
        else:
            # max conserva el primer índice en caso de empate.
            elegibles = (i for i in range(k) if n[i] < len(instancias))
            exploracion = 2 * log(t)
            brazo = max(elegibles, key=lambda i: aciertos[i] / n[i] +
                        sqrt(exploracion / n[i]))
        fila = instancias[n[brazo]]
        antes = contador.nuevas
        resultado = contador.consultar(brazos[brazo], [fila])
        if contador.nuevas != antes + 1 or resultado["n"] != 1:
            raise RuntimeError("Cada observación del bandido debe ser una generación nueva.")
        n[brazo] += 1
        aciertos[brazo] += resultado["aciertos"]
        traza.append({"consulta": t + 1, "brazo": brazo, "id": fila["id"],
                      "semilla": contador.semilla, "recompensa": resultado["aciertos"],
                      "n": n[brazo], "media": aciertos[brazo] / n[brazo]})

    ganador = max(range(k), key=lambda i: aciertos[i] / n[i])
    return {"ganador": ganador, "config": config(brazos[ganador]),
            "brazos": [{"brazo": i, "config": config(genes), "n": n[i],
                        "aciertos": aciertos[i], "media": aciertos[i] / n[i]}
                       for i, genes in enumerate(brazos)],
            "traza": traza, "parada": "presupuesto", **contador.resumen()}


@dataclass(frozen=True)
class ParametrosGenetico:
    poblacion: int = 12
    elite: int = 2
    mutacion: float = 0.2
    torneo: int = 3
    semilla: int = 0
    paciencia: int = 8
    generaciones: int = 50
    intentos_hijo: int = 10


def cruzar(a, b, rng):
    return tuple(rng.choice(par) for par in zip(a, b))


def mutar(genes, probabilidad, rng):
    return tuple(rng.randrange(8) if rng.random() < probabilidad else gen for gen in genes)


class Seguimiento:
    """Registra el incumbente cuando se decide con evaluaciones completas."""

    def __init__(self, contador, puntos):
        self.contador = contador
        self.puntos = iter(puntos)
        self.siguiente = next(self.puntos, None)
        self.recomendado = None
        self.puntaje = None
        self.traza = []

    def _registrar(self, limite):
        while self.siguiente is not None and self.siguiente <= limite:
            self.traza.append({"punto": self.siguiente,
                               "consultas": min(self.siguiente, self.contador.nuevas),
                               "config": self.recomendado})
            self.siguiente = next(self.puntos, None)

    def actualizar(self, genes, puntaje):
        self._registrar(self.contador.nuevas - 1)
        self.recomendado = config(genes)
        self.puntaje = puntaje

    def cerrar(self, parada, detalle):
        self._registrar(float("inf"))
        return {"config": self.recomendado, "busqueda": self.puntaje,
                "parada": parada, "puntos": self.traza, "traza": detalle,
                **self.contador.resumen()}


def genetico(contador, lote, poblacion, puntos=(), parametros=ParametrosGenetico()):
    p = parametros
    rng = Random(p.semilla)
    poblacion = list(poblacion)
    if not lote or len(poblacion) != p.poblacion or not 1 <= p.elite <= p.poblacion:
        raise ValueError("Revise la población, el lote y el tamaño de la élite.")
    if not 1 <= p.torneo <= p.poblacion or min(p.generaciones, p.paciencia, p.intentos_hijo) < 1:
        raise ValueError("Revise torneo, generaciones, paciencia e intentos.")
    if not 0 <= p.mutacion <= 1:
        raise ValueError("La probabilidad de mutación debe estar entre 0 y 1.")
    historial, fitness = [], {}
    seguimiento = Seguimiento(contador, puntos)
    mejor, estancadas, parada = -1, 0, "generaciones"

    for gen in range(1, p.generaciones + 1):
        previo = mejor
        nuevas_antes, cache_antes = contador.nuevas, contador.reusadas
        fila = {"generacion": gen, "poblacion": [config(g) for g in poblacion],
                "nuevos": 0, "repetidos": 0, "evaluacion_parcial": None,
                "selecciones": 0, "cruces": 0, "mutaciones": 0}
        for genes in poblacion:
            conocido = genes in fitness
            nota = contador.consultar(genes, lote)
            if nota["n"] < len(lote):
                fila["evaluacion_parcial"] = {"config": config(genes), **nota}
                parada = "presupuesto"
                break
            fitness[genes] = nota["aciertos"]
            fila["repetidos" if conocido else "nuevos"] += 1
            if nota["aciertos"] > mejor:
                mejor = nota["aciertos"]
                seguimiento.actualizar(genes, nota)
        estancadas = 0 if mejor > previo else estancadas + 1
        fila.update(consultas=contador.nuevas, mejor=seguimiento.recomendado,
                    puntaje=seguimiento.puntaje, sin_mejora=estancadas,
                    consultas_generacion=contador.nuevas - nuevas_antes,
                    cache_generacion=contador.reusadas - cache_antes)
        historial.append(fila)
        if contador.saldo == 0:
            parada = "presupuesto"
            break
        if estancadas >= p.paciencia:
            parada = "paciencia"
            break
        if gen == p.generaciones:
            break

        poblacion.sort(key=fitness.__getitem__, reverse=True)
        siguiente = poblacion[:p.elite]
        while len(siguiente) < p.poblacion:
            for _ in range(p.intentos_hijo):
                padres = [max(rng.sample(poblacion, p.torneo), key=fitness.__getitem__)
                          for _ in range(2)]
                hijo = mutar(cruzar(*padres, rng), p.mutacion, rng)
                fila["selecciones"] += 2
                fila["cruces"] += 1
                fila["mutaciones"] += 1  # Una aplicación del operador al individuo.
                if hijo not in fitness and hijo not in siguiente:
                    break
            siguiente.append(hijo)
        poblacion = siguiente

    return seguimiento.cerrar(parada, historial)


def descenso_referencia(contador, lote, inicial, puntos=(), max_pasadas=1):
    """Referencia provisional basada en el descenso fijo de la primera entrega."""
    actual = inicial
    seguimiento = Seguimiento(contador, puntos)
    historial = []
    nota = contador.consultar(actual, lote)
    if nota["n"] < len(lote):
        return seguimiento.cerrar("presupuesto", [{"config": config(actual), **nota}])
    seguimiento.actualizar(actual, nota)
    mejor = nota["aciertos"]
    puntaje_actual = mejor

    for pasada in range(1, max_pasadas + 1):
        anterior = actual
        for i, ranura in enumerate(RANURAS):
            siguiente, puntaje = actual, puntaje_actual
            for opcion in range(8):
                if opcion == actual[i]:
                    continue
                vecino = actual[:i] + (opcion,) + actual[i + 1:]
                nota = contador.consultar(vecino, lote)
                historial.append({"pasada": pasada, "ranura": ranura, "config": config(vecino),
                                  "consultas": contador.nuevas, **nota})
                if nota["n"] < len(lote):
                    return seguimiento.cerrar("presupuesto", historial)
                if nota["aciertos"] > mejor:
                    mejor = nota["aciertos"]
                    seguimiento.actualizar(vecino, nota)
                if nota["aciertos"] > puntaje:
                    siguiente, puntaje = vecino, nota["aciertos"]
            actual, puntaje_actual = siguiente, puntaje
        if actual == anterior:
            return seguimiento.cerrar("sin cambios", historial)
    return seguimiento.cerrar("pasadas", historial)


def halving_referencia(contador, instancias, candidatos, tamanos, puntos=()):
    """Referencia provisional. Redondea supervivientes hacia arriba."""
    seguimiento = Seguimiento(contador, puntos)
    activos, historial = list(candidatos), []
    for ronda, m in enumerate(tamanos, 1):
        lote = instancias[:m]
        if len(lote) != m or not m or not activos:
            raise ValueError("Cada ronda necesita candidatos y un prefijo válido.")
        fila = {"ronda": ronda, "m": m, "candidatos": [], "supervivientes": None}
        historial.append(fila)
        notas = {}
        for genes in activos:
            antes = contador.nuevas
            nota = contador.consultar(genes, lote)
            fila["candidatos"].append({"config": config(genes), "nuevas": contador.nuevas - antes,
                                       "saldo": contador.saldo, **nota})
            if nota["n"] < m:
                return seguimiento.cerrar("presupuesto", historial)
            notas[genes] = nota
        orden = sorted(activos, key=lambda g: (-notas[g]["aciertos"], g))
        seguimiento.actualizar(orden[0], notas[orden[0]])
        if len(orden) == 1:
            fila["supervivientes"] = [config(orden[0])]
            return seguimiento.cerrar("un superviviente", historial)
        activos = orden[:(len(orden) + 1) // 2]
        fila["supervivientes"] = [config(g) for g in activos]
    return seguimiento.cerrar("rondas", historial)
