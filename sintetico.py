"""Contrato explícito y oráculo sintético sin GPU (Felipe).

Contrato (ver informe, sección «Contrato del modelo»)
-----------------------------------------------------
* Una configuración es una tupla de d ranuras; la ranura s toma un índice
  en {0, ..., k_s - 1}, más una temperatura t en {0.0, 0.3, 0.7}.
* Una **regla** es un conjunto de pares (ranura, opción). La regla se cumple
  en la configuración c si alguna de sus parejas coincide: existe (s, o) en
  la regla con c[s] = o (una disyunción sobre elecciones de ranura).
* Una **instancia** es una lista de reglas. Es exitosa (cuenta 1) solo si
  se cumplen todas; si falla alguna cuenta 0 y la traza indica la primera
  regla violada (todo-o-nada, como el verificador real).
* Precisión de c sobre n instancias = aciertos / n.

Con t = 0.0 el resultado es exactamente el del contrato. Con t > 0 el
oráculo simula el muestreo: según (configuración, instancia, semilla) el
resultado se invierte con probabilidad proporcional a t, de forma
determinista (misma clave, mismo resultado), igual que la caché real.

El oráculo tiene la interfaz que usa `presupuesto.Corrida`: atributos
`cache` y `ruta_cache`, y métodos `evaluar(cfg, lote, semilla)` y
`validar(cfg, n, semilla)`.
"""
import hashlib
import random

from presupuesto import RANURAS, Resultado


def _u(*partes):
    """Número pseudoaleatorio en [0, 1) fijado por la clave."""
    h = hashlib.blake2b(repr(partes).encode(), digest_size=8).digest()
    return int.from_bytes(h, "big") / 2 ** 64


def cumple(regla, cfg):
    return any(cfg[s] == o for s, o in regla)


def exito(instancia, cfg):
    """(1, None) si cumple todas sus reglas; (0, índice de la primera violada)."""
    for j, regla in enumerate(instancia["reglas"]):
        if not cumple(regla, cfg):
            return 0, j
    return 1, None


def generar_instancias(m, opciones=8, ranuras=RANURAS, semilla=0, reglas=(1, 3)):
    """m instancias sintéticas con entre reglas[0] y reglas[1] reglas cada una.

    Cada regla toca una o dos ranuras y admite cerca del 60 % de sus opciones:
    así hay configuraciones buenas y malas, y la precisión depende de varias
    ranuras a la vez (no son independientes).
    """
    rnd = random.Random(semilla)
    datos = []
    for i in range(m):
        rs = []
        for _ in range(rnd.randint(*reglas)):
            tocadas = rnd.sample(list(ranuras), rnd.choice((1, 1, 2)))
            regla = frozenset((s, o) for s in tocadas
                              for o in rnd.sample(range(opciones), max(1, round(0.6 * opciones))))
            rs.append(regla)
        datos.append({"id": i, "reglas": rs})
    return datos


class OraculoSintetico:
    """Oráculo determinista; `generaciones` cuenta las consultas realmente calculadas."""

    def __init__(self, validacion=(), ruido=0.25, trabajo=0):
        self.cache = {}
        self.ruta_cache = None
        self.validacion = list(validacion)
        self.ruido = ruido          # prob. de invertir el resultado a t = 0.7
        self.trabajo = trabajo      # iteraciones de hash extra por consulta (simula costo)
        self.generaciones = 0

    def _una(self, cfg, x, semilla):
        clave = (tuple(cfg[r] for r in RANURAS), float(cfg["temperatura"]), x["id"], semilla)
        if clave not in self.cache:
            self.generaciones += 1
            for _ in range(self.trabajo):
                _u(clave)
            r, violo = exito(x, cfg)
            t = float(cfg["temperatura"])
            if t > 0 and _u("temp", clave) < self.ruido * t / 0.7:
                r, violo = 1 - r, (None if r == 0 else "muestreo")
            self.cache[clave] = (r, violo)
        return self.cache[clave]

    def evaluar(self, cfg, instancias, semilla=1):
        res = [self._una(cfg, x, semilla) for x in instancias]
        trazas = [{"id": x["id"], "violo": v, "salida": ""}
                  for x, (r, v) in zip(instancias, res) if r == 0]
        return Resultado((len(res) - len(trazas)) / len(res), trazas, len(res))

    def validar(self, cfg, n=None, semilla=1):
        conjunto = self.validacion if n is None else self.validacion[:n]
        return self.evaluar(cfg, conjunto, semilla)


def precision_exacta(cfg, instancias):
    """Precisión del contrato (t = 0) calculada a mano, sin oráculo."""
    return sum(exito(x, cfg)[0] for x in instancias) / len(instancias)
