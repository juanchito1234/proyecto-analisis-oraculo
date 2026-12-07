"""Desde la raíz: python experimentos/crecimiento_descenso.py (requiere Pillow)."""
import ast
import csv
import gc
import io
import json
import os
import platform
import statistics
import sys
import tempfile
import time
from contextlib import redirect_stdout
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from presupuesto import Corrida, PresupuestoAgotado, RANURAS
from sintetico import OraculoSintetico, generar_instancias

SALIDA = RAIZ / "resultados/juan_jose/crecimiento"
TAMANOS = (25, 50, 100, 200, 400, 800)
INICIO = dict(rol=6, estrategia=2, formato=0, estilo=6, cierre=3, temperatura=0.0)


class CorridaEnMemoria(Corrida):
    """Mantener control de saldo y caché; excluir la persistencia del cronómetro."""
    def _guardar(self):
        pass


def cargar_descenso():
    ruta = RAIZ / "notebooks/variantes/descenso_coordenadas_temperatura.ipynb"
    nb = json.loads(ruta.read_text(encoding="utf8"))
    funciones = [n for celda in nb["cells"] if celda["cell_type"] == "code"
                 and "".join(celda["source"]).startswith("def buscar(")
                 for n in ast.parse("".join(celda["source"])).body
                 if isinstance(n, ast.FunctionDef) and n.name == "buscar"]
    funcion, = funciones
    entorno = {"PresupuestoAgotado": PresupuestoAgotado}
    exec(compile(ast.Module(body=[funcion], type_ignores=[]), str(ruta), "exec"), entorno)
    return entorno["buscar"]


def medir(buscar, modo, muestra, repeticion, temporal, k=8, inicial=None):
    m = len(muestra)
    opciones = {ranura: range(k) for ranura in RANURAS}
    if modo == "extendido":
        opciones["temperatura"] = (0.0, 0.3, 0.7)
    corrida = CorridaEnMemoria(modo, OraculoSintetico(trabajo=3), B=(5*k+4)*m, directorio=temporal)
    gc.collect()
    with redirect_stdout(io.StringIO()):
        inicio = time.perf_counter()
        r = buscar(corrida, INICIO if inicial is None else inicial, opciones, muestra, 1, 1)
        segundos = time.perf_counter() - inicio
    esperado = (1 + 5*(k-1) + (2 if modo == "extendido" else 0))*m
    assert r["pasadas_completas"] == 1 and r["consultas"] == esperado
    assert r["consultas"] + r["cache"] == r["techo"]
    return dict(m=m, modo=modo, repeticion=repeticion, segundos=segundos,
                consultas=r["consultas"], cache=r["cache"], solicitudes=r["techo"],
                B=corrida.B, pasadas_completas=r["pasadas_completas"])


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    buscar = cargar_descenso()
    datos = generar_instancias(max(TAMANOS), semilla=0)
    filas = []
    with tempfile.TemporaryDirectory() as temporal:
        modos = ("fijo", "extendido")
        for modo in modos:
            medir(buscar, modo, datos[:10], 0, temporal)
        for rep in range(1, 6):
            for m in (TAMANOS if rep % 2 else TAMANOS[::-1]):
                for modo in (modos if (rep + TAMANOS.index(m)) % 2 else modos[::-1]):
                    filas.append(medir(buscar, modo, datos[:m], rep, temporal))
    with (SALIDA/"mediciones.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


    notas = []
    tabla = ["| m | Fijo (ms) | Extendido (ms) | Consultas fijo | Consultas extendido |",
             "|---:|---:|---:|---:|---:|"]
    medianas = {}
    for modo, color in zip(modos, ("#23578a","#a24b1d")):
        grupos = [[f["segundos"] for f in filas if f["modo"]==modo and f["m"]==m] for m in TAMANOS]
        tiempos = [1000*statistics.median(g) for g in grupos]
        medianas[modo] = tiempos
        notas.append(f"En el modo {modo}, multiplicar m por 32 multiplicó la mediana del tiempo por {tiempos[-1]/tiempos[0]:.2f}.")
    for i,m in enumerate(TAMANOS):
        tabla.append(f"| {m} | {medianas['fijo'][i]:.2f} | {medianas['extendido'][i]:.2f} | {36*m} | {38*m} |")
    imagen = Image.new("RGB", (1200, 740), "white")
    trazo = ImageDraw.Draw(imagen)
    def fuente(size):
        try:
            return ImageFont.truetype("arial.ttf", size)
        except OSError:
            return ImageFont.load_default(size=size)
    maximo = max(f["segundos"]*1000 for f in filas)*1.02
    def punto(m, t):
        return (115 + 1010*m/max(TAMANOS), 605 - 450*t/maximo)
    trazo.text((60, 25), "Tiempo del descenso en CPU", font=fuente(36), fill="#152c39")
    trazo.text((60, 82), "Milisegundos por pasada · mediana de cinco repeticiones",font=fuente(22),fill="#394b59")
    for i in range(6):
        valor = maximo*i/5
        x,y = punto(0,valor)
        trazo.line((x,y,1130,y),fill="#d8dde0")
        trazo.text((x-15,y),f"{valor:.0f}",anchor="rm",font=fuente(18),fill="#394b59")
    for i,m in enumerate(TAMANOS):
        x,y = punto(m,0)
        trazo.text((x,y+14),str(m),anchor="mt",font=fuente(16),fill="#394b59")
    trazo.text((615,675),"Preguntas por candidato (m)",anchor="mt",font=fuente(22),fill="#394b59")
    for i,(modo,color) in enumerate(zip(modos,("#23578a","#a24b1d"))):
        puntos=[punto(m,t) for m,t in zip(TAMANOS,medianas[modo])]
        trazo.line(puntos,fill=color,width=4)
        for x,y in puntos:
            trazo.ellipse((x-5,y-5,x+5,y+5),fill=color)
        trazo.text((680+180*i,35),modo.capitalize(),font=fuente(24),fill=color)
    imagen.save(SALIDA/"tiempo_frente_a_m.png")
    texto = ["# Crecimiento del descenso por coordenadas", "",
             "Se ejecutó la función buscar del notebook de la variante en ambos modos. El fijo recorre cinco ranuras de ocho opciones; el extendido añade tres temperaturas. Inicio (6, 2, 0, 6, 3; 0,0), una pasada, semilla de evaluación 1. Cada tamaño usa un prefijo del mismo conjunto sintético (semilla 0, tres hashes adicionales por consulta). Ambos modos reciben exactamente las mismas preguntas y B = 44m, con cachés nuevas.",
             "", "## Resultados", "", *tabla, "", *notas, "",
             "Con una pasada más la inicialización se solicitan 41m resultados en el modo fijo y 44m en el extendido. La opción vigente ya está en caché en cada paso: se generan exactamente 36m y 38m resultados nuevos. Bajo un costo esperado constante por pregunta (tamaño acotado de las reglas, consultas de caché amortizadas), el trabajo crece como Θ(m) en ambos modos. El cociente temporal de referencia entre los extremos es 32. El tiempo observado incorpora gestión de memoria, cachés y ruido del sistema; no tiene por qué duplicarse exactamente al duplicar m.",
             "", "El cronómetro incluye búsqueda, evaluación, registro de candidatos en memoria y contabilidad; excluye creación de instancias, escritura de archivos y validación. Se alternó el orden de los modos y de tamaños, con una corrida inicial de calentamiento por modo. La gráfica muestra medianas; el CSV conserva las cinco repeticiones. Son tiempos de CPU sintética; el complemento por pares y las mediciones del modelo en GPU corresponden a experimentos separados.",
             "", f"Entorno: Python {platform.python_version()}, {platform.platform()}, {os.environ.get('PROCESSOR_IDENTIFIER', platform.machine())}.",
             "", "Reproducción: python experimentos/crecimiento_descenso.py"]
    (SALIDA/"analisis.md").write_text("\n".join(texto)+"\n", encoding="utf8")
    print("\n".join(tabla+notas))


if __name__ == "__main__":
    main()
