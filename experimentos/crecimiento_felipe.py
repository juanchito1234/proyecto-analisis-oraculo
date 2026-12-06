"""Validación experimental de Felipe (sin GPU): crecimiento medido frente a T(n) teórico.

Ejecutar desde la raíz del repositorio:

    python experimentos/crecimiento_felipe.py
    python experimentos/crecimiento_felipe.py --solo-graficas   # rehace las PNG desde los CSV

Genera en resultados/felipe/:
  * backtracking_C.csv / .png   tamaño variable |C| = k^5 (k = 2..6), m fijo
  * backtracking_m.csv / .png   tamaño variable m (10..160), |C| = 4^5 fijo
  * successive_halving.csv / .png  K = 128..4096, n0 = 2
  * comparacion_modos.json      backtracking original vs. temperatura con igual B
  * condiciones.json            parámetros, semillas, versión de Python y equipo

Cada consulta al oráculo sintético hace TRABAJO hashes (simula el costo fijo de
una generación); por eso el tiempo medido debe crecer como el número de
consultas. Se repite con SEMILLAS y se reporta la mediana.
"""
import csv
import json
import platform
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import NullFormatter, ScalarFormatter

from backtracking import ORDEN_OPCIONES, ORDEN_RANURAS, backtracking, hojas, numero_hojas
from presupuesto import B_COMUN, Corrida, PresupuestoAgotado
from sintetico import OraculoSintetico, generar_instancias
from successive_halving import conjunto_inicial, costo_teorico, successive_halving

SALIDA = RAIZ / "resultados" / "felipe"
SEMILLAS = (0, 1, 2)
TRABAJO = 10
LOTE = 4


class CorridaLocal(Corrida):
    """Misma contabilidad que Corrida, pero escribe el JSON solo al terminar.

    En Windows, reescribir el archivo en cada evaluación choca con el antivirus o
    el indexador (PermissionError en os.replace). Colab no tiene ese problema.
    """
    _al_final = False

    def _guardar(self):
        if self._al_final:
            super()._guardar()

    def terminar(self, mejor, motivo):
        self._al_final = True
        super().terminar(mejor, motivo)


def opciones(k):
    return {r: tuple(range(k)) for r in ORDEN_RANURAS}


def medir_bt(k, m, modo, podar, semilla):
    datos = generar_instancias(m, opciones=k, semilla=semilla)
    orac = OraculoSintetico(trabajo=TRABAJO)
    t0 = time.perf_counter()
    b = backtracking(lambda cfg, l: orac.evaluar(cfg, l), datos, modo,
                     orden_opciones=opciones(k), lote=LOTE, podar=podar)
    dt = time.perf_counter() - t0
    return dict(k=k, C=numero_hojas(modo, ORDEN_RANURAS, opciones(k)), m=m, modo=modo,
                poda=podar, semilla=semilla, segundos=dt, consultas=orac.generaciones,
                hojas_abandonadas=b.hojas_abandonadas, mejor=b.mejor[0])


def mediana(filas, clave_grupo):
    grupos = {}
    for f in filas:
        grupos.setdefault(tuple(f[c] for c in clave_grupo), []).append(f)
    out = []
    for g, fs in grupos.items():
        base = dict(fs[0])
        base.pop("semilla", None)
        base["segundos"] = statistics.median(f["segundos"] for f in fs)
        base["consultas"] = statistics.median(f["consultas"] for f in fs)
        base["hojas_abandonadas"] = statistics.median(f["hojas_abandonadas"] for f in fs)
        out.append(base)
    return out


def guardar_csv(nombre, filas):
    with open(SALIDA / nombre, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def grafica(nombre, series, xlabel, titulo):
    """series: lista de (etiqueta, xs, ys_medidos, ys_teoricos)."""
    fig, ejes = plt.subplots(1, 2, figsize=(11, 4.2))
    for etiqueta, xs, ys, teo in series:
        # Ajuste por mínimos cuadrados de c en t = c * T(n) (recta por el origen).
        c = sum(y * t for y, t in zip(ys, teo)) / sum(t * t for t in teo)
        linea, = ejes[0].plot(xs, ys, "o", label=f"{etiqueta} (medido)")
        ejes[0].plot(xs, [c * t for t in teo], "-", color=linea.get_color(), alpha=.6,
                     label=f"{etiqueta}: c·T(n)")
        ejes[1].plot(teo, ys, "o-", color=linea.get_color(), label=etiqueta)
    ejes[0].set_xscale("log", base=2); ejes[0].set_yscale("log")
    ejes[0].xaxis.set_major_formatter(ScalarFormatter())
    ejes[0].xaxis.set_minor_formatter(NullFormatter())
    ejes[0].set_xlabel(xlabel); ejes[0].set_ylabel("tiempo medido (s, mediana)")
    ejes[0].set_title(titulo); ejes[0].legend(fontsize=7)
    ejes[1].set_xlabel("T(n) teórico (consultas)"); ejes[1].set_ylabel("tiempo medido (s)")
    ejes[1].set_title("Tiempo frente a T(n): recta = mismo orden")
    ejes[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(SALIDA / nombre, dpi=130)
    plt.close(fig)


def experimento_C():
    filas = [medir_bt(k, 20, modo, podar, s)
             for k in (2, 3, 4, 5, 6) for modo in ("original", "temperatura")
             for podar in (False, True) for s in SEMILLAS]
    guardar_csv("backtracking_C.csv", filas)
    return graficar_C(filas)


def graficar_C(filas):
    med = mediana(filas, ("k", "modo", "poda"))
    series = []
    for modo in ("original", "temperatura"):
        for podar in (False, True):
            fs = sorted((f for f in med if f["modo"] == modo and f["poda"] == podar), key=lambda f: f["k"])
            series.append((f"{modo}{' + poda' if podar else ''}", [f["C"] for f in fs],
                           [f["segundos"] for f in fs], [f["C"] * f["m"] for f in fs]))
    grafica("backtracking_C.png", series, "|C| (hojas del árbol)",
            "Backtracking, m = 20: T(|C|, m) = |C|·m")
    return med


def experimento_m():
    filas = [medir_bt(4, m, modo, podar, s)
             for m in (10, 20, 40, 80, 160) for modo in ("original", "temperatura")
             for podar in (False, True) for s in SEMILLAS]
    guardar_csv("backtracking_m.csv", filas)
    return graficar_m(filas)


def graficar_m(filas):
    med = mediana(filas, ("m", "modo", "poda"))
    series = []
    for modo in ("original", "temperatura"):
        for podar in (False, True):
            fs = sorted((f for f in med if f["modo"] == modo and f["poda"] == podar), key=lambda f: f["m"])
            series.append((f"{modo}{' + poda' if podar else ''}", [f["m"] for f in fs],
                           [f["segundos"] for f in fs], [f["C"] * f["m"] for f in fs]))
    grafica("backtracking_m.png", series, "m (instancias por hoja)",
            "Backtracking, |C| = 4^5: T crece lineal en m")
    return med


def experimento_sh():
    esp = list(hojas())
    filas = []
    for K in (128, 256, 512, 1024, 2048, 4096):
        m = K                                        # n_{R-1} = n0 2^{R-1} = K: cabe sin topar
        for reutilizar in (True, False):
            for s in SEMILLAS:
                datos = generar_instancias(m if reutilizar else 2 * K, semilla=s)  # sin reutilizar: sum n_r = 2(K-1)
                orac = OraculoSintetico(trabajo=TRABAJO)
                t0 = time.perf_counter()
                tr = successive_halving(lambda cfg, l: orac.evaluar(cfg, l),
                                        conjunto_inicial(esp, K, s), datos, 2,
                                        reutilizar=reutilizar, consultas=lambda: orac.generaciones)
                filas.append(dict(K=K, reutilizar=reutilizar, semilla=s,
                                  segundos=time.perf_counter() - t0,
                                  consultas=orac.generaciones,
                                  teorico=costo_teorico(K, 2, reutilizar),
                                  rondas=len(tr.rondas), estado=tr.estado,
                                  hojas_abandonadas=0))
    guardar_csv("successive_halving.csv", filas)
    return graficar_sh(filas)


def graficar_sh(filas):
    med = mediana(filas, ("K", "reutilizar"))
    series = []
    for reutilizar in (False, True):
        fs = sorted((f for f in med if f["reutilizar"] == reutilizar), key=lambda f: f["K"])
        etiqueta = "sin reutilizar: K n0 log2 K" if not reutilizar else "reutilizando: K n0 (log2 K + 1)/2"
        series.append((etiqueta, [f["K"] for f in fs], [f["segundos"] for f in fs],
                       [f["teorico"] for f in fs]))
    grafica("successive_halving.png", series, "K = |C| candidatos iniciales",
            "Successive Halving, n0 = 2: Θ(K log K)")
    return med


def comparacion_modos():
    """Ambos modos del árbol real (8 opciones por ranura) con el mismo B, m y orden."""
    datos = generar_instancias(100, semilla=0)
    out = {}
    for B in (B_COMUN, 20_000):
        for modo in ("original", "temperatura"):
            orac = OraculoSintetico(trabajo=0)
            c = CorridaLocal(f"bt_{modo}_sintetico", orac, B, SALIDA / "corridas")
            b = backtracking(lambda cfg, l: c.evaluar(cfg, l, semilla=1), datos, modo, lote=16)
            c.terminar(b.mejor if b.mejor[1] else None, "árbol recorrido")
            out[f"B={B}|{modo}"] = b.resumen(consultas_nuevas=c.nuevas) | dict(
                B=B, saldo=c.saldo, aciertos_cache=c.aciertos_cache,
                orden_ranuras=list(ORDEN_RANURAS),
                orden_opciones={k: list(v) for k, v in ORDEN_OPCIONES.items()})
    (SALIDA / "comparacion_modos.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def leer_csv(nombre):
    """Relee un CSV crudo con sus tipos, para regenerar gráficas sin volver a medir."""
    def tipo(v):
        if v in ("True", "False"):
            return v == "True"
        for conv in (int, float):
            try:
                return conv(v)
            except ValueError:
                pass
        return v
    with open(SALIDA / nombre, encoding="utf-8") as f:
        return [{k: tipo(v) for k, v in fila.items()} for fila in csv.DictReader(f)]


def main():
    if "--solo-graficas" in sys.argv:
        graficar_C(leer_csv("backtracking_C.csv"))
        graficar_m(leer_csv("backtracking_m.csv"))
        graficar_sh(leer_csv("successive_halving.csv"))
        print("Gráficas regeneradas en", SALIDA)
        return
    SALIDA.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    res = dict(C=experimento_C(), m=experimento_m(), sh=experimento_sh(), modos=comparacion_modos())
    cond = dict(python=sys.version, plataforma=platform.platform(), procesador=platform.processor(),
                semillas=SEMILLAS, trabajo_por_consulta=TRABAJO, lote=LOTE,
                segundos_totales=round(time.time() - t0, 1),
                nota="Oráculo sintético (sintetico.py); tiempos son de CPU, no de GPU.")
    (SALIDA / "condiciones.json").write_text(json.dumps(cond, indent=1), encoding="utf-8")
    for nombre in ("C", "m", "sh"):
        print(f"--- {nombre}")
        for f in res[nombre]:
            print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in f.items()})
    print(json.dumps(res["modos"], ensure_ascii=False, indent=1)[:4000])


if __name__ == "__main__":
    main()
