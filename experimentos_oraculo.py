"""Ejecuta las dos comparaciones y conserva trazas, tablas y gráficas."""

import argparse
from dataclasses import asdict, replace
from hashlib import blake2b
from itertools import count
import json
from math import log2
from pathlib import Path
import platform
from random import Random
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from algoritmos_busqueda import (
    RANURAS, ParametrosGenetico, Presupuesto, config, descenso_referencia,
    espacio_fijo, genetico, halving_referencia, reparto,
)
from presupuesto import B_COMUN, Corrida, Resultado

RAIZ = Path(__file__).resolve().parent
SEMILLA_MUESTRA = 17
SEMILLA_CANDIDATOS = 0
SEMILLA_ORACULO = 1
INICIO_DESCENSO = (5, 2, 0, 6, 3)
B_BANDIDOS, K = 160, 8
B_CONVERGENCIA, M = B_COMUN, 25
PUNTOS = (25, 150, 300, 600, 900, 1200, 1500)
RONDAS = (12, 25, 50, 75, 100, 100, 100)
NOMBRES_CONVERGENCIA = {
    "Genético": "genetico",
    "Descenso fijo": "descenso_fijo",
    "Successive Halving": "successive_halving",
}


class ContadorComun:
    """Adapta el protocolo de búsqueda al contador compartido del equipo."""

    def __init__(self, corrida):
        self.corrida = corrida
        self.fallos = []

    @property
    def nuevas(self):
        return self.corrida.nuevas

    @property
    def reusadas(self):
        return self.corrida.aciertos_cache

    @property
    def saldo(self):
        return self.corrida.saldo

    def consultar(self, genes, lote):
        r = self.corrida.evaluar(config(genes), lote, SEMILLA_ORACULO, permitir_parcial=True)
        self.fallos.extend({"config": config(genes), **t} for t in r.trazas if "salida" in t)
        return {"aciertos": r.n - len(r.trazas), "n": r.n, "solicitadas": len(lote)}

    def resumen(self):
        return {"B": self.corrida.B, "consultas": self.nuevas, "cache": self.reusadas,
                "saldo": self.saldo, "semilla": SEMILLA_ORACULO,
                "registro_presupuesto": f"presupuesto/{self.corrida.ruta.name}"}

    def terminar(self, candidato, nota, motivo):
        mejor = (nota["aciertos"] / nota["n"], candidato) if nota is not None else None
        self.corrida.terminar(mejor, motivo)


class OraculoSimulado:
    """Devuelve al contador común las recompensas del simulador de la comparación."""

    def evaluar(self, cfg, lote, semilla=1):
        recompensas, _ = simular(cfg, lote, semilla)
        trazas = [{"id": fila["id"]} for fila, valor in zip(lote, recompensas) if not valor]
        return Resultado(sum(recompensas) / len(lote), trazas, len(lote))


def simular(cfg, lote, semilla):
    """Premia distintos genes según la fila y devuelve resultados estables."""
    genes = tuple(cfg[ranura] for ranura in RANURAS)
    recompensas = []
    for fila in lote:
        objetivo = sum((i + 1) * (g == (2 * i + 1) % 8) for i, g in enumerate(genes))
        dato = repr((semilla, fila["id"], genes)).encode("utf-8")
        valor = int.from_bytes(blake2b(dato, digest_size=4).digest(), "big") / 2**32
        recompensas.append(int(valor < 0.08 + 0.045 * objetivo))
    return recompensas, []


def fabrica_real(busqueda, reservado, directorio, *, directorio_presupuesto=None):
    from ayudas import cargar_modelo
    from oraculo import Oraculo

    modelo = cargar_modelo("qwen17b")
    caches = count()
    registros = directorio_presupuesto or Path(directorio) / "presupuesto"

    def crear(limite, nombre=None):
        if nombre is not None:
            oraculo = Oraculo(modelo, busqueda, reservado, cache=None, lote=16,
                              presupuesto=32_000_000)
            return ContadorComun(Corrida(nombre, oraculo, B=limite,
                                         directorio=registros))
        ruta = Path(directorio) / f"oraculo_{next(caches)}.json"
        oraculo = Oraculo(modelo, busqueda, reservado, cache=str(ruta),
                          lote=16, presupuesto=32_000_000)

        def evaluar(cfg, lote, semilla):
            r = oraculo.evaluar(cfg, lote, semilla=semilla, desc="generaciones nuevas")
            fallos = {t["id"] for t in r.trazas}
            if r.n != len(lote) or not fallos.issubset(fila["id"] for fila in lote):
                raise RuntimeError("El oráculo devolvió filas que no corresponden al lote.")
            return [int(fila["id"] not in fallos) for fila in lote], r.trazas

        return Presupuesto(evaluar, limite, SEMILLA_ORACULO)

    return crear


def fabrica_sintetica(directorio_presupuesto):
    def crear(limite, nombre=None):
        if nombre is None:
            return Presupuesto(simular, limite, SEMILLA_ORACULO)
        return ContadorComun(Corrida(nombre, OraculoSimulado(), B=limite,
                                     directorio=directorio_presupuesto))
    return crear


def particiones():
    datos = json.loads((RAIZ / "datos_visibles.json").read_text(encoding="utf-8"))
    busqueda = [x for x in datos if x["split"] == "busqueda"]
    reservado = [x for x in datos if x["split"] == "validacion"]
    Random(SEMILLA_MUESTRA).shuffle(busqueda)
    Random(SEMILLA_MUESTRA).shuffle(reservado)
    seguimiento, validacion = reservado[:30], reservado[30:]
    lotes = (busqueda, seguimiento, validacion)
    if len({fila["id"] for lote in lotes for fila in lote}) != sum(map(len, lotes)):
        raise ValueError("La búsqueda, el seguimiento y la validación deben ser disjuntos.")
    if len(busqueda) < max(RONDAS) or min(len(seguimiento), len(validacion)) == 0:
        raise ValueError("Las particiones visibles no tienen el tamaño necesario.")
    return lotes


def medir(cfg, lote, contador):
    if cfg is None:
        return None
    genes = tuple(cfg[s] for s in RANURAS)
    nota = contador.consultar(genes, lote)
    if nota["n"] != len(lote):
        raise RuntimeError("La medición reservada quedó incompleta.")
    return {**nota, "precision": nota["aciertos"] / nota["n"]}


def comparar_bandidos(crear, busqueda, validacion):
    brazos = Random(SEMILLA_CANDIDATOS).sample(list(espacio_fijo()), K)
    control = {"candidatos": [config(g) for g in brazos], "metodos": {}}
    # Cachés separadas también para validar. Cada método tiene el mismo costo.
    for nombre, uniforme in [("UCB1", False), ("Uniforme", True)]:
        corrida = reparto(brazos, busqueda, crear(B_BANDIDOS), uniforme)
        contador = crear(len(validacion))
        corrida["validacion"] = medir(corrida["config"], validacion, contador)
        corrida["costo_validacion"] = contador.resumen()
        corrida["ejemplos_fallos"] = contador.fallos[:3]
        control["metodos"][nombre] = corrida
    return control


def preparar_convergencia(busqueda):
    parametros = ParametrosGenetico()
    candidatos = Random(SEMILLA_CANDIDATOS).sample(list(espacio_fijo()), 48)
    poblacion = candidatos[:parametros.poblacion]
    lote = busqueda[:M]
    control = {
        "parametros_genetico": asdict(parametros),
        "partida_genetico": [config(g) for g in poblacion],
        "partida_descenso": config(INICIO_DESCENSO),
        "partida_halving": [config(g) for g in candidatos],
        "lote_fijo": [fila["id"] for fila in lote],
        "tamanos_halving": RONDAS, "puntos": PUNTOS,
        "referencias": "provisionales hasta el cotejo con Juan José y Felipe",
        "contador": "presupuesto.Corrida",
    }
    metodos = {
        "Genético": (genetico, (lote, poblacion, PUNTOS, parametros)),
        "Descenso fijo": (descenso_referencia, (lote, INICIO_DESCENSO, PUNTOS)),
        "Successive Halving": (halving_referencia, (busqueda, candidatos, RONDAS, PUNTOS)),
    }
    return control, metodos


def buscar_convergencia(nombre, buscar, argumentos, crear):
    contador = crear(B_CONVERGENCIA, NOMBRES_CONVERGENCIA[nombre])
    corrida = buscar(contador, *argumentos)
    contador.terminar(corrida["config"], corrida["busqueda"], corrida["parada"])
    return corrida


def medir_convergencia(nombre, corrida, crear, seguimiento, validacion):
    prefijo = NOMBRES_CONVERGENCIA[nombre]
    contador = crear(len(PUNTOS) * len(seguimiento), f"{prefijo}_seguimiento")
    for punto in corrida["puntos"]:
        punto["seguimiento"] = medir(punto["config"], seguimiento, contador)
    corrida["costo_seguimiento"] = contador.resumen()
    contador.terminar(None, None, "seguimiento completo")
    contador = crear(len(validacion), f"{prefijo}_validacion")
    corrida["validacion"] = medir(corrida["config"], validacion, contador)
    corrida["costo_validacion"] = contador.resumen()
    corrida["ejemplos_fallos"] = contador.fallos[:3]
    contador.terminar(corrida["config"], corrida["validacion"], "validación completa")


def comparar_convergencia(crear, busqueda, seguimiento, validacion):
    control, metodos = preparar_convergencia(busqueda)
    control["metodos"] = {
        nombre: buscar_convergencia(nombre, buscar, argumentos, crear)
        for nombre, (buscar, argumentos) in metodos.items()
    }
    for nombre, corrida in control["metodos"].items():
        medir_convergencia(nombre, corrida, crear, seguimiento, validacion)
    return control


def guardar_json(ruta, datos):
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def graficar_bandidos(metodos, destino, modo):
    import matplotlib.pyplot as plt

    fig, ejes = plt.subplots(1, 2, figsize=(11, 4), sharey=True, layout="constrained")
    fig.suptitle("Asignación · ensayo sintético" if modo == "sintetico" else "Asignación · Oráculo")
    for eje, (nombre, corrida) in zip(ejes, metodos.items()):
        pasos = {b["brazo"]: [(0, 0)] for b in corrida["brazos"]}
        for paso in corrida["traza"]:
            pasos[paso["brazo"]].append((paso["consulta"], paso["n"]))
        for brazo, puntos in pasos.items():
            puntos.append((corrida["consultas"], puntos[-1][1]))
            x, y = zip(*puntos)
            eje.step(x, y, where="post", label=f"Brazo {brazo}")
        eje.set(title=nombre, xlabel="Consultas nuevas")
    ejes[0].set_ylabel("Muestras acumuladas")
    ejes[1].legend(ncol=2, fontsize=8)
    fig.savefig(destino, dpi=160)
    plt.close(fig)


def graficar_convergencia(metodos, destino, modo):
    import matplotlib.pyplot as plt

    fig, eje = plt.subplots(figsize=(8, 4), layout="constrained")
    eje.set_title("Convergencia · ensayo sintético" if modo == "sintetico" else "Convergencia · Oráculo")
    for nombre, corrida in metodos.items():
        puntos = {p["consultas"]: 100 * p["seguimiento"]["precision"]
                  for p in corrida["puntos"] if p["seguimiento"] is not None}
        eje.plot(list(puntos), list(puntos.values()), "o-", label=nombre)
    eje.set(xlabel="Consultas nuevas consumidas", ylabel="Aciertos en seguimiento (%)")
    eje.legend()
    eje.grid(alpha=0.2)
    fig.savefig(destino, dpi=160)
    plt.close(fig)


def ejecutar(modo, variante, destino):
    destino.mkdir(parents=True, exist_ok=True)
    busqueda, seguimiento, validacion = particiones()
    metadatos = {
        "modo": modo, "datos": "datos_visibles.json", "semilla_muestra": SEMILLA_MUESTRA,
        "semilla_candidatos": SEMILLA_CANDIDATOS, "semilla_oraculo": SEMILLA_ORACULO,
        "temperatura": 0.0, "busqueda": [x["id"] for x in busqueda],
        "seguimiento": [x["id"] for x in seguimiento], "validacion": [x["id"] for x in validacion],
        "entorno": {"python": platform.python_version(), "sistema": platform.platform()},
    }
    with TemporaryDirectory(prefix="oraculo_ejecucion_") as temporal:
        if modo == "real":
            import torch
            crear = fabrica_real(busqueda, seguimiento + validacion, temporal,
                                 directorio_presupuesto=destino / "presupuesto")
            metadatos["entorno"].update(gpu=torch.cuda.get_device_name(), torch=torch.__version__)
            metadatos["modelo"] = "Qwen/Qwen3-1.7B"
        else:
            crear = fabrica_sintetica(destino / "presupuesto")
        comparaciones = (
            ("ucb1", comparar_bandidos, (busqueda, validacion), graficar_bandidos),
            ("genetico", comparar_convergencia, (busqueda, seguimiento, validacion), graficar_convergencia),
        )
        for nombre, comparar, lotes, graficar in comparaciones:
            if variante not in ("todo", nombre):
                continue
            datos = {**metadatos, **comparar(crear, *lotes)}
            ruta = destino / f"resultados_{nombre}.json"
            guardar_json(ruta, datos)
            graficar(datos["metodos"], destino / f"{nombre}.png", modo)
            print(f"\n{nombre} ({modo})")
            print("Método | Consultas/B | Validación | Parada")
            for metodo, corrida in datos["metodos"].items():
                val = corrida["validacion"]
                print(f"{metodo} | {corrida['consultas']}/{corrida['B']} | "
                      f"{val['aciertos']}/{val['n']} ({val['precision']:.1%}) | {corrida['parada']}")
            print(ruta)


def crecimiento(destino):
    import matplotlib.pyplot as plt

    destino.mkdir(parents=True, exist_ok=True)
    espacio = list(espacio_fijo())
    lote = [{"id": f"sintetica-{i}"} for i in range(512)]
    tamanos = [4, 8, 16, 32, 64]
    semillas = [0, 1, 2, 3, 4]
    registros = []
    for nombre in ("UCB1", "Genético"):
        for n in tamanos:
            for semilla in semillas:
                candidatos = Random(semilla).sample(espacio, n)
                contador = Presupuesto(simular, 512 if nombre == "UCB1" else 4 * n * 4, semilla)
                p = replace(ParametrosGenetico(), poblacion=n, generaciones=4, semilla=semilla)
                inicio = perf_counter_ns()
                if nombre == "UCB1":
                    corrida = reparto(candidatos, lote, contador)
                else:
                    corrida = genetico(contador, lote[:4], candidatos, parametros=p)
                registros.append({"algoritmo": nombre, "n": n, "semilla": semilla,
                                  "ns": perf_counter_ns() - inicio,
                                  "consultas": corrida["consultas"], "parada": corrida["parada"]})

    guardar_json(destino / "crecimiento.json", {
        "python": sys.version, "sistema": platform.platform(), "procesador": platform.processor(),
        "medicion": "perf_counter_ns, CPU, incluye simulador/caché/trazas, excluye preparación y gráficas",
        "ucb1": "n=K, B=512, lote de 512",
        "genetico": "n=población, G=4, m=4, B=16n, demás parámetros por defecto",
        "registros": registros,
    })
    fig, ejes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    fig.suptitle("Crecimiento medido en CPU · ensayo sintético")
    for eje, nombre in zip(ejes, ("UCB1", "Genético")):
        ms = [median(r["ns"] for r in registros if r["algoritmo"] == nombre and r["n"] == n)
              / 1e6 for n in tamanos]
        forma = tamanos if nombre == "UCB1" else [n * log2(n) for n in tamanos]
        eje.plot(tamanos, ms, "o-", label="Mediana de 5 corridas")
        eje.plot(tamanos, [ms[0] * x / forma[0] for x in forma], "--",
                 label="K (B fijo)" if nombre == "UCB1" else "P log₂ P (G y m fijos)")
        eje.set(title=nombre, xlabel="Brazos K" if nombre == "UCB1" else "Población P", ylabel="ms")
        eje.legend()
    fig.savefig(destino / "crecimiento.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--modo", choices=("sintetico", "real"), default="sintetico")
    parser.add_argument("--variante", choices=("ucb1", "genetico", "todo"), default="todo")
    parser.add_argument("--salida", type=Path)
    parser.add_argument("--crecimiento", action="store_true")
    args = parser.parse_args()
    destino = args.salida or RAIZ / "entregas" / f"ensayo_{args.modo}"
    ejecutar(args.modo, args.variante, destino)
    if args.crecimiento:
        crecimiento(destino)


if __name__ == "__main__":
    main()
