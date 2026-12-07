# %% [markdown]
"""
# Presupuesto común para las búsquedas del Proyecto Oráculo

Una unidad paga una generación para las cinco ranuras, una temperatura, una
instancia (su id en el conjunto de datos) y una semilla. Diez instancias nuevas
cuestan diez unidades. Repetir una petición resuelta cuesta cero y suma un
acierto de caché. Cada búsqueda arranca con el mismo B y cachés vacías.

Antes de evaluar, se agrupan las repeticiones y se reservan las generaciones
que caben en el saldo. Si solo queda una unidad para un lote de diez nuevas,
se calcula una y se conserva. Se lanza PresupuestoAgotado para que el método
termine con su mejor candidato evaluado sobre la muestra completa. Si aún no
hay uno, se guarda null. Una hoja podada tampoco compite por ser ganadora.

La validación usa su propia caché y contabilidad. El JSON de cada corrida
identifica el método, B, las generaciones, los aciertos de caché, el saldo,
el ganador y el motivo de parada. Para leer esta primera celda en VS Code,
abre presupuesto.py en la ventana interactiva de Python.
"""

# %%
import json
from copy import copy
from dataclasses import dataclass
from pathlib import Path
from threading import RLock
from uuid import uuid4

B_COMUN = 1500
RANURAS = ("rol", "estrategia", "formato", "estilo", "cierre")


class PresupuestoAgotado(Exception):
    """El lote solicitado no pudo completarse con el saldo disponible."""


@dataclass
class Resultado:
    precision: float
    trazas: list
    n: int


def _aislar(oraculo):
    # Comparte el modelo en GPU, pero ni los resultados ni el archivo de caché.
    aislado = copy(oraculo)
    aislado.cache = {}
    aislado.ruta_cache = None
    return aislado


class Corrida:
    def __init__(self, metodo, oraculo, B=B_COMUN, directorio="resultados/presupuesto"):
        if type(B) is not int or B < 0:
            raise ValueError("B debe ser un entero no negativo")
        self.metodo = metodo
        self.B = B
        self._busqueda = _aislar(oraculo)
        self._validacion = _aislar(oraculo)
        self._resultados = {}
        self.nuevas = self.aciertos_cache = self.inciertas = 0
        self.aciertos_validacion = 0
        self.motivo = "en curso"
        self.mejor = None
        self._lock = RLock()
        self.ruta = Path(directorio) / f"{metodo}-{uuid4().hex}.json"
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self._guardar()

    @property
    def saldo(self):
        return self.B - self.nuevas - self.inciertas

    def _guardar(self):
        resumen = dict(metodo=self.metodo, B=self.B, consultas_nuevas=self.nuevas,
                       aciertos_cache=self.aciertos_cache, saldo=self.saldo,
                       reservas_sin_confirmar=self.inciertas, motivo_parada=self.motivo,
                       mejor=self.mejor, validacion=dict(
                           consultas_nuevas=len(self._validacion.cache),
                           aciertos_cache=self.aciertos_validacion))
        temporal = self.ruta.with_suffix(".tmp")
        temporal.write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
        temporal.replace(self.ruta)

    def evaluar(self, config, instancias, semilla=1, *, permitir_parcial=False):
        """Exige un lote completo salvo que se soliciten las filas resueltas."""
        with self._lock:
            lote = list(instancias)
            if not lote:
                raise ValueError("La evaluación requiere al menos una instancia")
            cfg = {k: config[k] for k in RANURAS}
            cfg["temperatura"] = float(config["temperatura"])
            firma = tuple(cfg.values())
            claves = [(firma, x["id"], semilla) for x in lote]
            nuevas = {}
            for clave, x in zip(claves, lote):
                if clave not in self._resultados and clave not in nuevas:
                    if len(nuevas) < self.saldo:
                        nuevas[clave] = x
            if nuevas:
                if self.motivo != "en curso":
                    raise RuntimeError("La corrida ya terminó")
                antes = len(self._busqueda.cache)
                self.inciertas += len(nuevas)
                self._guardar()
                try:
                    r = self._busqueda.evaluar(cfg, list(nuevas.values()), semilla=semilla)
                    if r.n != len(nuevas):
                        raise RuntimeError("El oráculo devolvió un lote incompleto")
                    fallos = {t["id"]: t for t in r.trazas}
                    for clave, x in nuevas.items():
                        self._resultados[clave] = fallos.get(x["id"])
                except BaseException:
                    # Un fallo de GPU puede ocurrir entre generación y verificación.
                    confirmadas = len(self._busqueda.cache) - antes
                    self.nuevas += confirmadas
                    self.inciertas -= confirmadas
                    self.motivo = "error de evaluación"
                    self._guardar()
                    raise
                self.nuevas += len(nuevas)
                self.inciertas -= len(nuevas)
            resueltas = [c for c in claves if c in self._resultados]
            self.aciertos_cache += len(resueltas) - len(nuevas)
            if len(resueltas) != len(claves):
                self.motivo = "presupuesto agotado"
                if not permitir_parcial:
                    self._guardar()
                    raise PresupuestoAgotado
            trazas = [self._resultados[c] for c in resueltas if self._resultados[c] is not None]
            self._guardar()
            n = len(resueltas)
            return Resultado((n - len(trazas)) / n if n else 0.0, trazas, n)

    def terminar(self, mejor, motivo):
        with self._lock:
            self.mejor = (dict(config=mejor[1], precision=mejor[0])
                          if mejor and mejor[1] is not None else None)
            self.motivo = "presupuesto agotado" if self.saldo == 0 else motivo
            self._guardar()
            print(self.motivo, self.mejor, self.ruta)

    def validar(self, config, n=None, semilla=1):
        """Delega en el validador original con una caché exclusiva de validación."""
        with self._lock:
            antes = len(self._validacion.cache)
            try:
                r = self._validacion.validar(config, n=n, semilla=semilla)
                self.aciertos_validacion += r.n - (len(self._validacion.cache) - antes)
                return r
            finally:
                self._guardar()
