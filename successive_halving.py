"""Successive Halving (eliminación por rondas) con el contador común (Felipe).

Referencia por rondas para la comparación de convergencia de Jesús.

Decisiones fijadas antes de correr
----------------------------------
* Conjunto inicial: ``conjunto_inicial(espacio, K, semilla)`` toma una muestra
  reproducible de K configuraciones (``random.Random(semilla).sample``).
* Ronda r (r = 0, 1, ...): la muestra es ``n_r = min(n0 * 2**r, m)``.
* Reutilización (por defecto ``reutilizar=True``): la ronda r usa el prefijo
  ``instancias[:n_r]``. Las primeras ``n_{r-1}`` ya se pagaron en la ronda
  anterior y la caché de la corrida las sirve gratis, así que cada
  superviviente solo paga ``n_r - n_{r-1}`` preguntas nuevas. Con
  ``reutilizar=False`` cada ronda usa un bloque disjunto de ``n_r`` instancias
  nuevas (la versión del enunciado, costo ``|C| n0 log2|C|``).
* Orden y desempate: precisión descendente; en empate gana el que aparece
  antes en el conjunto inicial (desempate fijo y reproducible).
* Redondeo: sobreviven ``ceil(|C_r| / 2)`` candidatos; con |C| potencia de 2
  es exactamente la mitad. Se para cuando queda un solo candidato o cuando la
  muestra ya no puede crecer (``n_r = m`` en dos rondas seguidas no aporta).
* Presupuesto: si el contador lanza ``PresupuestoAgotado`` a mitad de ronda,
  la ronda queda parcial y se recomienda el líder de la última ronda completa.
"""
from dataclasses import dataclass, field
import math
import random
import time

from presupuesto import PresupuestoAgotado


def conjunto_inicial(espacio, K, semilla=0):
    """Muestra reproducible de K configuraciones del espacio."""
    return [dict(c) for c in random.Random(semilla).sample(list(espacio), K)]


def costo_teorico(K, n0, reutilizar=True, m=None):
    """Consultas nuevas que exige SH completo con K candidatos (sin caché previa).

    Con K = 2^R:  reutilizar=False -> K n0 R ;  reutilizar=True -> K n0 (R + 1) / 2.
    La función también vale para K que no es potencia de 2 y para muestras
    topadas por m (suma exacta ronda a ronda).
    """
    activos, total, previo, r = K, 0, 0, 0
    while activos > 1:
        n_r = n0 * 2 ** r if m is None else min(n0 * 2 ** r, m)
        total += activos * ((n_r - previo) if reutilizar else n_r)
        previo = n_r
        activos = math.ceil(activos / 2)
        r += 1
    return total


@dataclass
class Traza:
    rondas: list = field(default_factory=list)
    puntos_control: list = field(default_factory=list)
    recomendado: dict = None
    precision_recomendado: float = None
    n_recomendado: int = 0
    estado: str = "COMPLETA"
    consultas_nuevas: int = 0
    segundos: float = 0.0


def successive_halving(evaluar, candidatos, instancias, n0=2, *, reutilizar=True,
                       consultas=None, saldo=None, dos_finalistas=False):
    """Ejecuta SH y devuelve una `Traza`.

    `evaluar(cfg, lote)` devuelve un objeto con `trazas` y `n`; `consultas()` y
    `saldo()` (opcionales) leen el contador común para registrar el gasto real.
    """
    consultas = consultas or (lambda: None)
    saldo = saldo or (lambda: None)
    candidatos = [dict(c) for c in candidatos]
    instancias = list(instancias)
    m = len(instancias)
    if not candidatos:
        raise ValueError("Se requiere al menos un candidato")
    tr = Traza()
    activos = list(range(len(candidatos)))      # índices en el conjunto inicial
    inicio_consultas = consultas() or 0
    previo, offset, r = 0, 0, 0
    t0 = time.perf_counter()
    while len(activos) > 1:
        n_r = min(n0 * 2 ** r, m)
        if reutilizar:
            lote = instancias[:n_r]
            nuevas_por = n_r - previo
        else:
            if offset + n_r > m:
                tr.estado = "SIN INSTANCIAS"
                break
            lote = instancias[offset:offset + n_r]
            nuevas_por = n_r
        antes = consultas()
        puntajes = {}
        completa = True
        try:
            for j in activos:
                res = evaluar(candidatos[j], lote)
                puntajes[j] = (len(lote) - len(res.trazas)) / len(lote)
        except PresupuestoAgotado:
            completa = False
        despues = consultas()
        orden = sorted(puntajes, key=lambda j: (-puntajes[j], j))
        fila = dict(ronda=r, activos=len(activos), n_r=n_r,
                    preguntas_nuevas_por_candidato=nuevas_por,
                    costo_teorico_ronda=len(activos) * nuevas_por,
                    consultas_nuevas_ronda=None if antes is None else despues - antes,
                    saldo=saldo(), completa=completa,
                    evaluados=len(puntajes),
                    supervivientes=[], puntajes={j: puntajes[j] for j in orden})
        if not completa:
            tr.estado = "TRUNCADA"
            tr.rondas.append(fila)
            break
        ultima = len(activos) == 2 or (reutilizar and n_r == m)
        sobreviven = orden[:2] if dos_finalistas and ultima else orden[:math.ceil(len(activos) / 2)]
        fila["supervivientes"] = sobreviven
        tr.rondas.append(fila)
        lider = orden[0]
        tr.recomendado = candidatos[lider]
        tr.precision_recomendado = puntajes[lider]
        tr.n_recomendado = n_r
        tr.puntos_control.append(dict(ronda=r, consultas=despues, config=candidatos[lider],
                                      precision=puntajes[lider], n=n_r))
        if dos_finalistas and ultima:
            break
        activos = sobreviven
        previo, offset, r = n_r, offset + n_r, r + 1
        if reutilizar and n_r == m and len(activos) > 1:
            # La muestra no puede crecer más: se elige el líder con todas las instancias.
            activos = activos[:1]
    if len(activos) == 1 and tr.recomendado is None and tr.estado == "COMPLETA":
        tr.recomendado = candidatos[activos[0]]   # K = 1: nada que comparar
    tr.consultas_nuevas = (consultas() or 0) - inicio_consultas
    tr.segundos = time.perf_counter() - t0
    return tr


def eliminacion_sucesiva_modificada(evaluar, instancias, n0=2, *, semilla=0,
                                    consultas=None, saldo=None):
    """Dos torneos a temperatura cero y mejora local de la ganadora global.

    Usar la misma Corrida y semilla de generación en todas las evaluaciones.
    La semilla de este argumento solo controla la partición y los desempates.
    Los índices de supervivientes son locales a su mitad, en el orden barajado.
    """
    from backtracking import hojas, ORDEN_RANURAS

    lote = list(instancias)
    if len(lote) != 100 or not isinstance(n0, int) or not 1 <= n0 <= 100:
        raise ValueError("Se requieren 100 instancias y un n0 entero entre 1 y 100")
    candidatos = list(hojas())
    random.Random(semilla).shuffle(candidatos)
    mitad = len(candidatos) // 2
    salida = dict(estado="COMPLETA", recomendado=None, precision_recomendado=None,
                  semilla_particion=semilla, torneos=[], mejoras=[])
    inicio = consultas() if consultas else 0

    def aciertos(config):
        resultado = evaluar(config, lote)
        if resultado.n != len(lote):
            raise PresupuestoAgotado
        return len(lote) - len(resultado.trazas)

    try:
        ganadoras = []
        for grupo in (candidatos[:mitad], candidatos[mitad:]):
            tr = successive_halving(evaluar, grupo, lote, n0, consultas=consultas,
                                    saldo=saldo, dos_finalistas=True)
            registro = dict(estado=tr.estado, rondas=tr.rondas, finalistas=[])
            salida["torneos"].append(registro)
            if tr.estado != "COMPLETA":
                raise PresupuestoAgotado
            ultima = tr.rondas[-1]
            for indice in ultima["supervivientes"]:
                registro["finalistas"].append(dict(config=grupo[indice],
                                                    precision=ultima["puntajes"][indice]))
            ganadoras.append((tr.recomendado, tr.precision_recomendado))

        actual, precision = max(ganadoras, key=lambda par: par[1])
        puntos = round(precision * len(lote))
        salida.update(recomendado=actual, precision_recomendado=precision)
        # Primer vecino estrictamente mejor. Cada aceptación reinicia el recorrido.
        while True:
            for ranura in ORDEN_RANURAS:
                for indice in range(8):
                    if indice == actual[ranura]:
                        continue
                    vecino = dict(actual)
                    vecino[ranura] = indice
                    nuevos = aciertos(vecino)
                    if nuevos > puntos:
                        actual, puntos = vecino, nuevos
                        salida["mejoras"].append(dict(ranura=ranura, config=actual,
                                                      aciertos=puntos))
                        salida.update(recomendado=actual, precision_recomendado=puntos / 100)
                        break
                else:
                    continue
                break
            else:
                break
    except PresupuestoAgotado:
        salida["estado"] = "TRUNCADA"
    salida["consultas_nuevas"] = consultas() - inicio if consultas else None
    return salida