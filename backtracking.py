"""Backtracking con poda por cota superior en las hojas (Entregable 4, Felipe).

Dos modos sobre el mismo recorrido en profundidad:

* ``original``: cinco niveles (una ranura por nivel) y temperatura fija 0.0.
  Hojas = producto de las opciones de las cinco ranuras (8^5 = 32 768).
* ``temperatura``: tras fijar las cinco ranuras se abre un sexto nivel con
  tres hojas, una por temperatura (0.0, 0.3, 0.7). Hojas = 3 * 8^5 = 98 304.

Poda (la única que se demuestra admisible): en una hoja con ``a`` aciertos
tras ``k`` de ``m`` instancias, la precisión final sobre esa muestra es a lo
sumo ``(a + m - k) / m``. Si esa cota no supera la mejor precisión completa
(el incumbente) la hoja no puede ganar y se abandona. La cota vale para una
hoja y una muestra fijas; no dice nada de otros nodos. La poda interna
heurística queda desactivada porque el modelo es una caja negra y no existe
una cota que acote todas las extensiones de un nodo interno.

El módulo no depende de la GPU: recibe una función ``evaluar(cfg, lote)``
que devuelve un objeto con ``trazas`` (solo fallos) y ``n``, y que lanza
``PresupuestoAgotado`` cuando el contador común se queda sin saldo. En los
notebooks esa función es ``Corrida.evaluar``; en las pruebas, un oráculo
sintético.
"""
from collections import Counter
from dataclasses import dataclass, field
import itertools
import time

from presupuesto import PresupuestoAgotado, RANURAS

TEMPERATURAS = (0.0, 0.3, 0.7)

# Orden de la primera entrega, derivado de las trazas de fallo.
ORDEN_RANURAS = ("cierre", "formato", "estilo", "estrategia", "rol")
ORDEN_OPCIONES = {
    "cierre":     (3, 6, 2, 7, 5, 4, 1, 0),
    "formato":    (0, 4, 6, 2, 1, 7, 3, 5),
    "estilo":     (6, 2, 0, 3, 4, 1, 5, 7),
    "estrategia": (2, 1, 5, 4, 6, 7, 0, 3),
    "rol":        (5, 2, 3, 0, 1, 4, 6, 7),
}


def numero_hojas(modo="original", orden_ranuras=ORDEN_RANURAS, orden_opciones=ORDEN_OPCIONES):
    """|C| del modo: producto de opciones por ranura, por 3 si se agrega la temperatura."""
    total = 3 if modo == "temperatura" else 1
    for r in orden_ranuras:
        total *= len(orden_opciones[r])
    return total


def cota_superior(aciertos, k, m):
    """Mejor precisión alcanzable por una hoja con `aciertos` tras `k` de `m`."""
    return (aciertos + m - k) / m


@dataclass
class Busqueda:
    """Estado y contabilidad de un recorrido."""
    modo: str
    temperaturas: tuple
    m: int
    hojas_totales: int
    mejor: tuple = (-1.0, None)          # (precisión completa, config)
    estado: str = "COMPLETA"
    hojas_visitadas: int = 0             # hojas cuya evaluación empezó
    hojas_completas: int = 0             # evaluadas sobre las m instancias
    hojas_abandonadas: int = 0           # cortadas por la cota
    instancias_consultadas: int = 0      # sum k por hoja (nuevas + caché)
    instancias_ahorradas: int = 0        # sum (m - k) en hojas abandonadas
    temperaturas_visitadas: Counter = field(default_factory=Counter)
    registro: list = field(default_factory=list)
    segundos: float = 0.0

    def resumen(self, consultas_nuevas=None):
        return dict(
            modo=self.modo, estado=self.estado, m=self.m,
            hojas_totales=self.hojas_totales,
            hojas_visitadas=self.hojas_visitadas,
            hojas_completas=self.hojas_completas,
            hojas_abandonadas=self.hojas_abandonadas,
            instancias_consultadas=self.instancias_consultadas,
            instancias_ahorradas=self.instancias_ahorradas,
            consultas_nuevas=consultas_nuevas,
            temperaturas_visitadas={str(t): n for t, n in
                                    sorted(self.temperaturas_visitadas.items())},
            mejor_precision=None if self.mejor[1] is None else self.mejor[0],
            mejor_config=self.mejor[1],
            segundos=round(self.segundos, 3),
        )


def hojas(orden_ranuras=ORDEN_RANURAS, orden_opciones=ORDEN_OPCIONES,
          temperaturas=(0.0,)):
    """Genera las hojas en el orden exacto del recorrido en profundidad."""
    niveles = [orden_opciones[r] for r in orden_ranuras]
    for combo in itertools.product(*niveles):
        base = dict(zip(orden_ranuras, combo))
        for t in temperaturas:
            cfg = {r: base[r] for r in RANURAS if r in base}
            cfg["temperatura"] = float(t)
            yield cfg


def _evaluar_hoja(evaluar, cfg, instancias, incumbente, lote, podar):
    """Evalúa una hoja por lotes y la abandona en cuanto la cota no supera al incumbente."""
    m = len(instancias)
    aciertos = k = 0
    for i in range(0, m, lote):
        parte = instancias[i:i + lote]
        r = evaluar(cfg, parte)
        aciertos += len(parte) - len(r.trazas)
        k += len(parte)
        if podar and incumbente >= 0.0 and k < m and cota_superior(aciertos, k, m) <= incumbente:
            return aciertos, k, True
    return aciertos, k, False


def backtracking(evaluar, instancias, modo="original", *, orden_ranuras=ORDEN_RANURAS,
                 orden_opciones=ORDEN_OPCIONES, lote=16, podar=True,
                 usar_poda_interna_heuristica=False, al_visitar=None):
    """Recorre el árbol y devuelve un objeto `Busqueda` con el mejor y la contabilidad.

    `modo` es "original" (temperatura 0.0) o "temperatura" (tres hojas por tupla).
    El recorrido termina con estado "COMPLETA" si agota el árbol o "TRUNCADA" si
    el contador común lanza `PresupuestoAgotado`. Una hoja interrumpida por el
    presupuesto no compite: el mejor es siempre una hoja evaluada sobre las m
    instancias.
    """
    if usar_poda_interna_heuristica:
        raise ValueError("La poda interna no es admisible para una caja negra; "
                         "no se implementa sin una cota demostrada.")
    if modo not in ("original", "temperatura"):
        raise ValueError("modo debe ser 'original' o 'temperatura'")
    temps = (0.0,) if modo == "original" else TEMPERATURAS
    instancias = list(instancias)
    if not instancias:
        raise ValueError("Se requiere al menos una instancia")
    total = numero_hojas(modo, orden_ranuras, orden_opciones)
    b = Busqueda(modo, temps, len(instancias), total)
    t0 = time.perf_counter()
    try:
        for cfg in hojas(orden_ranuras, orden_opciones, temps):
            b.hojas_visitadas += 1
            b.temperaturas_visitadas[cfg["temperatura"]] += 1
            ti = time.perf_counter()
            aciertos, k, abandonada = _evaluar_hoja(evaluar, cfg, instancias,
                                                    b.mejor[0], lote, podar)
            b.instancias_consultadas += k
            if abandonada:
                b.hojas_abandonadas += 1
                b.instancias_ahorradas += b.m - k
                prec = None
            else:
                b.hojas_completas += 1
                prec = aciertos / b.m
                if b.mejor[1] is None or prec > b.mejor[0]:
                    b.mejor = (prec, dict(cfg))
            fila = dict(paso=b.hojas_visitadas, config=dict(cfg), aciertos=aciertos,
                        instancias_evaluadas=k, abandonada=abandonada, precision=prec,
                        cota=cota_superior(aciertos, k, b.m),
                        mejor=b.mejor[0] if b.mejor[1] else None,
                        segundos=round(time.perf_counter() - ti, 4))
            b.registro.append(fila)
            if al_visitar:
                al_visitar(fila)
    except PresupuestoAgotado:
        # La hoja en curso queda incompleta: se cuenta como visitada pero no compite.
        b.estado = "TRUNCADA"
    b.segundos = time.perf_counter() - t0
    return b


def enumeracion_exhaustiva(evaluar, instancias, modo="original", *,
                           orden_ranuras=ORDEN_RANURAS, orden_opciones=ORDEN_OPCIONES):
    """Evalúa todas las hojas sobre todas las instancias. Devuelve (mejor, tabla)."""
    temps = (0.0,) if modo == "original" else TEMPERATURAS
    instancias = list(instancias)
    tabla = []
    mejor = (-1.0, None)
    for cfg in hojas(orden_ranuras, orden_opciones, temps):
        r = evaluar(cfg, instancias)
        prec = (len(instancias) - len(r.trazas)) / len(instancias)
        tabla.append((prec, cfg))
        if mejor[1] is None or prec > mejor[0]:
            mejor = (prec, cfg)
    return mejor, tabla
