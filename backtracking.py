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

Sustentación individual (Felipe): ``elegir_opciones`` es la función que elige
las opciones de la categoría que el árbol está expandiendo. Sin regla devuelve
todas en el orden fijo (el recorrido de la segunda entrega). Las reglas son:

1. Sobre la mejor configuración que devolvió el árbol se prueba cambiar el
   índice de una ranura, temperatura incluida; si la precisión sube, se acepta
   (``refinar_vecinos``). El árbol deja una reserva del presupuesto para ello.
2. En cada categoría se siguen las dos opciones de mejor cota. La cota de una
   opción es (a + m − k)/m tras el primer lote de su hoja representante (la
   opción con el resto de categorías en su primera opción).
3. Los índices de la primera categoría se parten en dos grupos; el
   backtracking corre en cada grupo con la mitad del presupuesto y se devuelve
   el mejor.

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
    regla: int = None                    # None, 2 o 3 (la 1 actúa después del árbol)
    grupo: tuple = None                  # regla 3: índices de la primera categoría
    cotas: list = field(default_factory=list)   # regla 2: cota de cada opción

    def resumen(self, consultas_nuevas=None):
        extra = {} if self.regla is None else dict(regla=self.regla, grupo=self.grupo,
                                                   cotas_calculadas=len(self.cotas))
        return dict(
            **extra,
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


@dataclass
class Arbol:
    """Lo que necesita `elegir_opciones` para decidir en cada categoría."""
    evaluar: object
    instancias: list
    niveles: tuple                       # categorías en orden de expansión
    opciones: dict                       # categoría -> opciones en el orden fijo
    lote: int
    busqueda: Busqueda
    regla: int = None
    grupo: tuple = None


def _completar(parcial, ctx):
    """Hoja representante: lo ya fijado y la primera opción en el resto de categorías."""
    cfg = {r: parcial.get(r, ctx.opciones[r][0]) for r in ctx.niveles}
    t = cfg.pop("temperatura", 0.0)
    cfg = {r: cfg[r] for r in RANURAS if r in cfg}
    cfg["temperatura"] = float(t)
    return cfg


def elegir_opciones(nivel, parcial, ctx):
    """Elige las opciones de la categoría que el árbol está expandiendo, en orden de visita.

    Sin regla: todas, en el orden fijo. Regla 2: las dos de mejor cota.
    Regla 3: en la primera categoría, solo las del grupo asignado.
    """
    categoria = ctx.niveles[nivel]
    opciones = list(ctx.opciones[categoria])
    if ctx.regla == 3 and nivel == 0:
        return [o for o in opciones if o in ctx.grupo]
    if ctx.regla == 2 and len(opciones) > 2:
        m = len(ctx.instancias)
        primeras = ctx.instancias[:ctx.lote]
        puntaje = []
        for i, o in enumerate(opciones):
            rep = _completar({**parcial, categoria: o}, ctx)
            r = ctx.evaluar(rep, primeras)        # puede lanzar PresupuestoAgotado
            aciertos = len(primeras) - len(r.trazas)
            cota = cota_superior(aciertos, len(primeras), m)
            ctx.busqueda.cotas.append(dict(nivel=nivel, categoria=categoria, opcion=o,
                                           representante=rep, cota=cota))
            puntaje.append((-cota, i, o))         # empate: el orden fijo decide
        return [o for _, _, o in sorted(puntaje)[:2]]
    return opciones


def _recorrer(nivel, parcial, ctx):
    """Recorrido en profundidad: genera las hojas en el orden que dicta `elegir_opciones`."""
    if nivel == len(ctx.niveles):
        yield _completar(parcial, ctx)
        return
    for o in elegir_opciones(nivel, parcial, ctx):
        yield from _recorrer(nivel + 1, {**parcial, ctx.niveles[nivel]: o}, ctx)


def backtracking(evaluar, instancias, modo="original", *, orden_ranuras=ORDEN_RANURAS,
                 orden_opciones=ORDEN_OPCIONES, lote=16, podar=True,
                 usar_poda_interna_heuristica=False, al_visitar=None,
                 regla=None, grupo=None):
    """Recorre el árbol y devuelve un objeto `Busqueda` con el mejor y la contabilidad.

    `modo` es "original" (temperatura 0.0) o "temperatura" (tres hojas por tupla).
    El recorrido termina con estado "COMPLETA" si agota el árbol o "TRUNCADA" si
    el contador común lanza `PresupuestoAgotado`. Una hoja interrumpida por el
    presupuesto no compite: el mejor es siempre una hoja evaluada sobre las m
    instancias. `regla` (2 o 3) cambia `elegir_opciones`; con la regla 3,
    `grupo` son los índices de la primera categoría que se recorren.
    """
    if usar_poda_interna_heuristica:
        raise ValueError("La poda interna no es admisible para una caja negra; "
                         "no se implementa sin una cota demostrada.")
    if modo not in ("original", "temperatura"):
        raise ValueError("modo debe ser 'original' o 'temperatura'")
    if regla not in (None, 2, 3) or (regla == 3) != (grupo is not None):
        raise ValueError("regla debe ser None, 2 o 3 (la 3 exige grupo; la 1 es refinar_vecinos)")
    temps = (0.0,) if modo == "original" else TEMPERATURAS
    instancias = list(instancias)
    if not instancias:
        raise ValueError("Se requiere al menos una instancia")
    total = numero_hojas(modo, orden_ranuras, orden_opciones)
    b = Busqueda(modo, temps, len(instancias), total, regla=regla,
                 grupo=None if grupo is None else tuple(grupo))
    niveles = tuple(orden_ranuras) + (("temperatura",) if modo == "temperatura" else ())
    ctx = Arbol(evaluar, instancias, niveles, {**orden_opciones, "temperatura": temps},
                lote, b, regla, b.grupo)
    t0 = time.perf_counter()
    try:
        for cfg in _recorrer(0, {}, ctx):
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


def _vecinos(cfg, modo, orden_ranuras, orden_opciones):
    """Configuraciones que difieren de `cfg` en una sola ranura (o en la temperatura).

    Primero la temperatura y luego las ranuras de la más profunda a la primera:
    son las hermanas que el árbol ya midió, así que salen de la caché.
    """
    if modo == "temperatura":
        for t in TEMPERATURAS:
            if t != cfg["temperatura"]:
                yield "temperatura", {**cfg, "temperatura": float(t)}
    for r in reversed(orden_ranuras):
        for o in orden_opciones[r]:
            if o != cfg[r]:
                yield r, {**cfg, r: o}


def refinar_vecinos(evaluar, instancias, mejor, modo="temperatura", *,
                    orden_ranuras=ORDEN_RANURAS, orden_opciones=ORDEN_OPCIONES,
                    lote=16, al_probar=None):
    """Regla 1: cambia el índice de una ranura de la mejor configuración; si sube, se acepta.

    Primera mejora: al aceptar un vecino se vuelve a probar desde él, hasta que
    ningún cambio suba o se agote el presupuesto. Cada vecino se evalúa con la
    misma poda por cota (solo interesa si supera al actual). Un vecino ya
    probado no se repite: no superó a un actual menor o igual.
    Devuelve dict(mejor, estado, registro).
    """
    instancias = list(instancias)
    m = len(instancias)
    actual = (mejor[0], dict(mejor[1]))
    probadas = {tuple(sorted(actual[1].items()))}
    registro, estado = [], "SIN MEJORA"
    try:
        mejoro = True
        while mejoro:
            mejoro = False
            for ranura, cfg in _vecinos(actual[1], modo, orden_ranuras, orden_opciones):
                firma = tuple(sorted(cfg.items()))
                if firma in probadas:
                    continue
                probadas.add(firma)
                a, k, abandonada = _evaluar_hoja(evaluar, cfg, instancias, actual[0], lote, True)
                prec = None if abandonada else a / m
                acepta = prec is not None and prec > actual[0]
                fila = dict(paso=len(registro) + 1, ranura=ranura, valor=cfg[ranura],
                            config=dict(cfg), aciertos=a, instancias_evaluadas=k,
                            abandonada=abandonada, precision=prec,
                            cota=cota_superior(a, k, m), acepta=acepta,
                            mejor=prec if acepta else actual[0])
                registro.append(fila)
                if al_probar:
                    al_probar(fila)
                if acepta:
                    actual, mejoro, estado = (prec, dict(cfg)), True, "MEJORÓ"
                    break
    except PresupuestoAgotado:
        estado += " (TRUNCADA)"
    return dict(mejor=actual, estado=estado, registro=registro)


def backtracking_regla(regla, nueva_corrida, instancias, *, B, modo="temperatura",
                       lote=16, semilla=1, reserva=None, orden_ranuras=ORDEN_RANURAS,
                       orden_opciones=ORDEN_OPCIONES, al_visitar=None, al_probar=None):
    """Corre el backtracking con la regla 1, 2 o 3 sobre las mismas instancias.

    `nueva_corrida(nombre, B)` crea un contador (presupuesto.Corrida) con caché
    vacía. Reglas 1 y 2 usan una corrida con B; la regla 1 deja `reserva`
    consultas (por defecto B // 3) para probar los vecinos. La regla 3 abre una
    corrida por grupo con la mitad de B cada una. Devuelve (resumen, busquedas).
    """
    if regla not in (1, 2, 3):
        raise ValueError("regla debe ser 1, 2 o 3")
    instancias = list(instancias)
    opciones = dict(orden_ranuras=orden_ranuras, orden_opciones=orden_opciones)
    busquedas, corridas, refinamiento = [], [], None

    def correr(nombre, B_i, evaluar_de, **kw):
        c = nueva_corrida(nombre, B_i)
        corridas.append(c)
        bt = backtracking(evaluar_de(c), instancias, modo, lote=lote,
                          al_visitar=al_visitar, **opciones, **kw)
        busquedas.append(bt)
        return c, bt

    directo = lambda c: (lambda cfg, parte: c.evaluar(cfg, parte, semilla=semilla))
    if regla == 1:
        reserva = B // 3 if reserva is None else reserva

        def con_reserva(c):
            def evaluar(cfg, parte):
                # El árbol se detiene antes de tocar la reserva de los vecinos.
                if c.saldo - reserva < len(parte):
                    raise PresupuestoAgotado
                return c.evaluar(cfg, parte, semilla=semilla)
            return evaluar
        c, bt = correr("backtracking_regla1", B, con_reserva)
        mejor = bt.mejor
        if mejor[1] is not None:
            refinamiento = refinar_vecinos(directo(c), instancias, mejor, modo, lote=lote,
                                           al_probar=al_probar, **opciones)
            mejor = refinamiento["mejor"]
        c.terminar(mejor if mejor[1] is not None else None, "árbol y vecinos recorridos")
    elif regla == 2:
        c, bt = correr("backtracking_regla2", B, directo, regla=2)
        mejor = bt.mejor
        c.terminar(mejor if mejor[1] is not None else None, "árbol recorrido")
    else:
        primera = tuple(orden_opciones[orden_ranuras[0]])
        mitad = len(primera) // 2
        mejor = (-1.0, None)
        for i, (grupo, B_i) in enumerate(((primera[:mitad], B // 2),
                                          (primera[mitad:], B - B // 2)), 1):
            c, bt = correr(f"backtracking_regla3_grupo{i}", B_i, directo, regla=3, grupo=grupo)
            c.terminar(bt.mejor if bt.mejor[1] is not None else None, "árbol del grupo recorrido")
            if bt.mejor[1] is not None and (mejor[1] is None or bt.mejor[0] > mejor[0]):
                mejor = bt.mejor
    resumen = dict(
        regla=regla, modo=modo, B=B, m=len(instancias), semilla=semilla,
        reserva_vecinos=reserva if regla == 1 else None,
        mejor_precision=None if mejor[1] is None else mejor[0],
        mejor_config=mejor[1],
        consultas_nuevas=sum(c.nuevas for c in corridas),
        arboles=[bt.resumen(consultas_nuevas=c.nuevas) for c, bt in zip(corridas, busquedas)],
        refinamiento=None if refinamiento is None else dict(
            estado=refinamiento["estado"], vecinos_probados=len(refinamiento["registro"]),
            aceptados=sum(f["acepta"] for f in refinamiento["registro"]),
            registro=refinamiento["registro"]),
        corridas=[str(getattr(c, "ruta", "")) for c in corridas],
    )
    return resumen, busquedas
