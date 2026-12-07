"""Genera la evidencia sintética de cierre y coteja las referencias sin GPU."""

import ast
import json
from collections import Counter
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from math import log
from pathlib import Path
from random import Random
from statistics import mean, median
from sys import path
from time import perf_counter_ns
from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RAIZ = Path(__file__).resolve().parents[1]
path.insert(0, str(RAIZ))

from algoritmos_busqueda import (
    RANURAS, ParametrosGenetico, Presupuesto, config, espacio_fijo, genetico,
    reparto,
)
from experimentos_oraculo import medir, particiones, preparar_convergencia, simular
from successive_halving import successive_halving

SALIDA = RAIZ / "entregas" / "cierre_ucb1_genetico"
PRESUPUESTOS = (32, 64, 128, 256, 512)
K = 8


def leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def guardar(nombre, datos):
    (SALIDA / nombre).write_text(
        json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def archivar_ucb1():
    muestras = (18, 23, 23, 18, 21, 18, 18, 21)
    aciertos = (1, 3, 3, 1, 2, 1, 1, 2)
    metodos = {
        nombre: {"muestras_por_brazo": asignacion, "aciertos_por_brazo": aciertos,
                 "consultas": sum(asignacion), "aciertos_busqueda": sum(aciertos),
                 "validacion": {"aciertos": 6, "n": 57}, "ganador": 1}
        for nombre, asignacion in (("UCB1", muestras), ("Uniforme", (20,) * K))
    }
    guardar("ucb1_real_resumen.json", {
        "modo": "real", "gpu": "Tesla T4", "tipo": "resumen de salidas visibles",
        "fuente": "https://colab.research.google.com/drive/1horIo2kD8tHZXcHJjO-er9rhFIcKEJ35",
        "configuracion_ganadora": config((6, 5, 6, 5, 2)), "metodos": metodos,
    })
    fig, ax = plt.subplots(figsize=(7.6, 3.2), layout="constrained")
    for nombre, desplazamiento, color in (
        ("UCB1", -.19, "#1f4e79"), ("Uniforme", .19, "#8a9db0")
    ):
        ax.bar([i + desplazamiento for i in range(K)],
               metodos[nombre]["muestras_por_brazo"], .38, label=nombre, color=color)
    ax.set(xlabel="Brazo", ylabel="Consultas nuevas", xticks=range(K), ylim=(0, 29))
    ax.legend(ncols=2, loc="upper right")
    fig.savefig(SALIDA / "ucb1_real.png", dpi=160)
    plt.close(fig)


def comparar_ucb1(busqueda, validacion):
    # Se fijan los candidatos del experimento original y se varían las recompensas.
    brazos = Random(0).sample(list(espacio_fijo()), K)
    b = 160
    registros = []
    for semilla in range(1, 31):
        fila = {"semilla": semilla}
        for nombre, uniforme in (("UCB1", False), ("Uniforme", True)):
            r = reparto(brazos, busqueda, Presupuesto(simular, b, semilla), uniforme)
            v = medir(r["config"], validacion, Presupuesto(simular, len(validacion), semilla))
            fila[nombre] = {
                "consultas": r["consultas"], "aciertos_busqueda": sum(x["aciertos"] for x in r["brazos"]),
                "aciertos_validacion": v["aciertos"], "ganador": r["ganador"],
                "recompensas": [x["recompensa"] for x in r["traza"]],
            }
        registros.append(fila)
    metricas = ("aciertos_busqueda", "aciertos_validacion")
    resumen = {}
    for clave in metricas:
        diferencias = [r["UCB1"][clave] - r["Uniforme"][clave] for r in registros]
        resumen[clave] = {
            "media_ucb1": mean(r["UCB1"][clave] for r in registros),
            "media_uniforme": mean(r["Uniforme"][clave] for r in registros),
            "media_diferencia": mean(diferencias),
            "ucb1_gana": sum(d > 0 for d in diferencias),
            "empates": sum(d == 0 for d in diferencias),
            "uniforme_gana": sum(d < 0 for d in diferencias),
        }
    guardar("ucb1_semillas.json", {
        "modo": "sintetico", "B": b, "K": K, "n_validacion": len(validacion),
        "candidatos": [config(g) for g in brazos], "registros": registros, "resumen": resumen,
    })
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained")
    for nombre, color in (("UCB1", "#1f4e79"), ("Uniforme", "#c56a09")):
        medias = [mean(r[nombre]["recompensas"][i] for r in registros) for i in range(b)]
        acumuladas = [sum(medias[:i]) for i in range(b+1)]
        axes[0].plot(range(b+1), acumuladas, label=nombre, color=color)
    axes[0].set(xlabel="Consultas nuevas", ylabel="Aciertos acumulados medios", title="Búsqueda")
    axes[0].legend()
    diferencias = Counter(r["UCB1"]["aciertos_validacion"] - r["Uniforme"]["aciertos_validacion"]
                          for r in registros)
    axes[1].bar(sorted(diferencias), [diferencias[x] for x in sorted(diferencias)], color="#1f4e79")
    axes[1].set(xlabel="Aciertos de UCB1 menos uniforme", ylabel="Semillas", title="Validación")
    for ax in axes:
        ax.grid(axis="y", alpha=.2)
    fig.savefig(SALIDA / "ucb1_semillas.png", dpi=160)
    plt.close(fig)


def pendiente(x, y):
    lx, ly = [log(v) for v in x], [log(v) for v in y]
    mx, my = mean(lx), mean(ly)
    return sum((a-mx)*(b-my) for a,b in zip(lx, ly)) / sum((a-mx)**2 for a in lx)


def medir_presupuestos(busqueda):
    candidatos = Random(0).sample(list(espacio_fijo()), 12)
    datos = {}
    for nombre in ("UCB1", "Genético"):
        resultados = []
        for b in PRESUPUESTOS:
            tiempos, consultas = [], []
            for semilla in range(1, 6):
                p = replace(ParametrosGenetico(), semilla=semilla, paciencia=50)
                for _ in range(7):
                    contador = Presupuesto(simular, b, semilla)
                    inicio = perf_counter_ns()
                    if nombre == "UCB1":
                        r = reparto(candidatos[:K], busqueda, contador)
                    else:
                        r = genetico(contador, busqueda[:4], candidatos, parametros=p)
                    tiempos.append(perf_counter_ns() - inicio)
                    consultas.append(r["consultas"])
            assert set(consultas) == {b}
            resultados.append({"B": b, "consultas": b, "mediana_ns": median(tiempos),
                               "tiempos_ns": tiempos})
        datos[nombre] = {"resultados": resultados,
                         "pendiente_loglog": pendiente(PRESUPUESTOS,
                                                        [r["mediana_ns"] for r in resultados])}
    previo = leer(RAIZ / "entregas/ensayo_sintetico/crecimiento.json")["registros"]
    for nombre, d in datos.items():
        registros = [r for r in previo if r["algoritmo"] == nombre]
        tam = sorted({r["n"] for r in registros})
        tiempos = [median(r["ns"] for r in registros if r["n"] == n) for n in tam]
        referencia = tam if nombre == "UCB1" else [n * log(n) for n in tam]
        d["ensayo_tamano"] = {"n": tam, "medianas_ns": tiempos,
                              "pendiente_frente_a_n": pendiente(tam, tiempos),
                              "pendiente_frente_a_referencia": pendiente(referencia, tiempos)}
    guardar("crecimiento_presupuesto.json", {"modo": "sintetico", "K": K, "P": 12,
            "lote_genetico": 4, "paciencia_genetico": 50, "semillas": list(range(1, 6)),
            "repeticiones_por_semilla": 7, "metodos": datos})
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6), layout="constrained", sharey=True)
    for ax, (nombre, d) in zip(axes, datos.items()):
        tiempos = [r["mediana_ns"]/1e6 for r in d["resultados"]]
        ax.loglog(PRESUPUESTOS, tiempos, "o-", label=f"Mediana, pendiente {d['pendiente_loglog']:.2f}")
        ax.loglog(PRESUPUESTOS, [tiempos[0]*b/PRESUPUESTOS[0] for b in PRESUPUESTOS],
                  "--", label="Referencia lineal en B")
        ax.set(xlabel="Presupuesto B", title=nombre)
        ax.grid(alpha=.2)
        ax.legend(fontsize=8)
    axes[0].set_ylabel("Tiempo de búsqueda (ms)")
    fig.savefig(SALIDA / "crecimiento_presupuesto.png", dpi=160)
    plt.close(fig)


def cotejar_referencias(busqueda):
    control, metodos = preparar_convergencia(busqueda)
    descent, args = metodos["Descenso fijo"]
    lote, inicial, puntos = args
    referencia = leer(RAIZ / "resultados/referencia_descenso_fijo.json")
    assert config(inicial) == referencia["configuracion_inicial"]
    assert list(RANURAS) == referencia["orden_ranuras"]
    celdas = leer(RAIZ / "notebooks/descenso_coordenadas.ipynb")["cells"]
    codigo = next("".join(c["source"]) for c in celdas
                  if "def descenso_coordenadas(" in "".join(c["source"]))
    arbol = ast.parse(codigo)
    funcion = next(n for n in arbol.body
                   if isinstance(n, ast.FunctionDef) and n.name == "descenso_coordenadas")
    resultados_descenso = []
    for semilla in range(1, 11):
        contador = Presupuesto(simular, 1500, semilla)
        historial = []
        def observar(cfg, _historial, semilla):
            nota = contador.consultar(tuple(cfg[k] for k in RANURAS), lote)
            historial.append((cfg, nota["aciertos"]))
            return nota["aciertos"] / nota["n"]
        estado = {"evaluar_y_registrar": observar, "SLOTS": list(RANURAS), "historial": []}
        exec(compile(ast.Module(body=[funcion], type_ignores=[]),
                     "notebooks/descenso_coordenadas.ipynb", "exec"), estado)
        with redirect_stdout(StringIO()):
            cfg, _, _ = estado["descenso_coordenadas"](config(inicial), referencia["max_pasadas"], semilla)
        r = descent(Presupuesto(simular, 1500, semilla), lote, inicial, puntos)
        assert historial[1:] == [(e["config"], e["aciertos"]) for e in r["traza"]]
        assert cfg == r["config"] and contador.nuevas == r["consultas"] == 900
        resultados_descenso.append({"semilla": semilla, "consultas": r["consultas"],
                                    "config": cfg, "aciertos": r["busqueda"]["aciertos"]})

    halving, args = metodos["Successive Halving"]
    lote_sh, candidatos, tamanos, puntos = args
    archivado = leer(RAIZ / "entregas/comparacion_genetico_contador_comun/resultado.json")
    assert archivado["partida_halving"] == [config(g) for g in candidatos]
    resultados_sh = []
    for semilla in range(1, 11):
        contador = Presupuesto(simular, 1500, semilla)
        def evaluar(cfg, lote):
            nota = contador.consultar(tuple(cfg[k] for k in RANURAS), lote)
            assert nota["n"] == len(lote)
            return SimpleNamespace(n=nota["n"], trazas=[None] * (nota["n"] - nota["aciertos"]))
        original = successive_halving(evaluar, [config(g) for g in candidatos], lote_sh, n0=tamanos[0],
                                      consultas=lambda: contador.nuevas, saldo=lambda: contador.saldo)
        r = halving(Presupuesto(simular, 1500, semilla), lote_sh, candidatos, tamanos, puntos)
        resultados_sh.append({
            "semilla": semilla,
            "referencia_kaggle": {"consultas": r["consultas"], "config": r["config"],
                                  "n_r": [e["m"] for e in r["traza"]]},
            "implementacion_repositorio": {"consultas": original.consultas_nuevas,
                                            "config": original.recomendado,
                                            "n_r": [e["n_r"] for e in original.rondas]},
            "misma_configuracion": r["config"] == original.recomendado,
        })
    guardar("cotejo_referencias.json", {"modo": "sintetico", "descenso": resultados_descenso,
            "successive_halving": resultados_sh, "referencia_descenso": "notebooks/descenso_coordenadas.ipynb",
            "referencia_sh": "successive_halving.py", "candidatos_halving": len(candidatos),
            "costo_real_kaggle_halving": archivado["metodos"]["Successive Halving"]["consultas"],
            "lote_descenso_kaggle": len(lote), "lote_descenso_referencia_documentada": referencia["muestra_por_candidato"],
            "semilla_candidatos": control["parametros_genetico"]["semilla"]})


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    busqueda, _, validacion = particiones()
    archivar_ucb1()
    comparar_ucb1(busqueda, validacion)
    medir_presupuestos(busqueda)
    cotejar_referencias(busqueda)
