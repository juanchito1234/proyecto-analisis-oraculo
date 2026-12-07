# %% [markdown]
"""
# Evaluación completa del archivo de prueba

Primero leemos todas las instancias y contamos cuántas contienen cada regla.
La etiqueta de partición solo sirve para elegir el ensayo de validación visible.
Cada fila del archivo de prueba elegido se conserva hasta el informe final.

Cada id de regla debe tener un verificador. El oráculo aplica las reglas de la
instancia con sus respectivos parámetros y devuelve el primer fallo. Si falta
algún verificador, se identifica la instancia afectada y queda pendiente.
Solo una corrida con todas las filas evaluadas tiene precisión global.
"""
# %%
import ast
import json
from collections import Counter


def normalizar(datos):
    if not datos:
        raise ValueError("El archivo de prueba está vacío")
    salida, vistos = [], set()
    for i, original in enumerate(datos):
        x = dict(original)
        x["id"] = str(x.get("id", f"prueba_{i}"))
        if x["id"] in vistos:
            raise ValueError(f"ID duplicado en el archivo: {x['id']}")
        vistos.add(x["id"])
        for k in ("ids", "kwargs"):
            valor = x.get(k)
            if isinstance(valor, str):
                try:
                    valor = json.loads(valor)
                except json.JSONDecodeError:
                    valor = ast.literal_eval(valor)
            if not isinstance(valor, list):
                raise ValueError(f"Instancia {x['id']}: {k} debe ser una lista")
            x[k] = valor
        if (not isinstance(x.get("prompt"), str) or not x["ids"]
                or len(x["ids"]) != len(x["kwargs"])
                or not all(isinstance(id_, str) and id_ for id_ in x["ids"])
                or not all(isinstance(kw, dict) for kw in x["kwargs"])):
            raise ValueError(f"Instancia {x['id']}: revisar prompt, reglas y parámetros")
        salida.append(x)
    return salida


def inventariar(datos, registro):
    familias = Counter()
    faltantes = {}
    for x in datos:
        reglas = set(x["ids"])
        familias.update(reglas)
        for regla in sorted(reglas - registro.keys()):
            faltantes.setdefault(regla, []).append(x["id"])
    return dict(instancias_leidas=len(datos), instancias_por_familia=dict(sorted(familias.items())),
                sin_verificador=faltantes)


def evaluar_archivo(datos, registro, evaluar):
    """evaluar(lote) devuelve n y las trazas de primera regla fallida del oráculo."""
    filas, disponibles = [], []
    for x in datos:
        faltan = sorted(set(x["ids"]) - registro.keys())
        filas.append(dict(id=x["id"], reglas=x["ids"], faltantes=faltan,
                          estado="pendiente", acierto=None, primera_regla_fallida=None))
        if not faltan:
            disponibles.append(x)
    fallos = {}
    if disponibles:
        r = evaluar(disponibles)
        ids = {x["id"] for x in disponibles}
        fallos = {t["id"]: t["violo"] for t in r.trazas}
        if r.n != len(disponibles) or len(fallos) != len(r.trazas) or not fallos.keys() <= ids:
            raise ValueError("Las trazas del oráculo no corresponden al lote enviado")
    for fila in filas:
        if not fila["faltantes"]:
            fallo = fallos.get(fila["id"])
            if fallo is not None and fallo not in fila["reglas"]:
                raise ValueError(f"Regla fallida ajena a la instancia {fila['id']}")
            fila.update(estado="evaluada", acierto=fallo is None, primera_regla_fallida=fallo)
    n = len(datos)
    aciertos = sum(f["acierto"] is True for f in filas)
    completa = n > 0 and len(disponibles) == n
    return dict(estado="completa" if completa else "incompleta", instancias_leidas=n,
                instancias_evaluadas=len(disponibles), aciertos_confirmados=aciertos,
                precision_global=aciertos/n if completa else None, filas=filas)


# Pares de control para los cinco verificadores presentes en el prueba.json local.
CASOS = {
    "copy:copying_simple": ({"prompt_to_repeat": "Repeat this request."}, "Repeat this request.", "Done."),
    "change_case:english_capital": ({}, "THE CHILDREN ARE READING THEIR BOOKS IN THE GARDEN.",
                                    "The children are reading their books in the garden."),
    "keywords:word_count_different_numbers": ({"keyword": "investment", "frequency": 3, "relation": "less than"},
                                              "one investment", "investment investment investment"),
    "length_constraints:nth_paragraph_first_word": (
        {"num_paragraphs": 2, "nth_paragraph": 2, "first_word": "young"},
        "First paragraph.\n\nyoung readers.", "First paragraph.\n\nOld readers."),
    "first_word:first_word_answer": ({"first_word": "phrase"}, "Phrase one.", "Another phrase."),
}


def probar_verificadores(familias, registro):
    pruebas = {}
    for regla in familias:
        if regla not in registro or regla not in CASOS:
            pruebas[regla] = "sin verificador" if regla not in registro else "sin par de ensayo"
            continue
        kw, valida, invalida = CASOS[regla]
        verificador = registro[regla](regla)
        verificador.build_description(**kw)
        if not verificador.check_following(valida) or verificador.check_following(invalida):
            raise ValueError(f"Falló el par válido/inválido de {regla}")
        pruebas[regla] = "válida aceptada e inválida rechazada"
    return pruebas
