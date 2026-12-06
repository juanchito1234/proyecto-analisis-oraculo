"""Ensayo CPU del prueba.json de dos filas. Ejecutar desde la raíz con IFEvalG instalado.

python tests/ensayo_evaluacion.py ../prueba.json --salida resultados/ensayo_evaluacion.json
"""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from evaluacion_archivo import evaluar_archivo, inventariar, normalizar, probar_verificadores


def ensayar(archivo):
    from open_instruct.IFEvalG.instructions_registry import INSTRUCTION_DICT
    # El ensayo solo usa la verificación de texto del oráculo. No carga el modelo.
    try:
        import torch
    except ModuleNotFoundError:
        torch = SimpleNamespace(no_grad=lambda: lambda funcion: funcion)
    with patch.dict(sys.modules, torch=torch):
        from oraculo import Oraculo, Resultado
    datos = normalizar(json.loads(archivo.read_text(encoding="utf-8-sig")))
    # Respuestas fijas para los IDs del archivo local. La primera cumple la regla
    # de copia y falla una posterior. La segunda usa "investment" una sola vez.
    por_id = {x["id"]: x for x in datos}
    respuestas = {"429": por_id["429"]["kwargs"][0]["prompt_to_repeat"], "428": "One investment."}
    assert set(respuestas) == set(por_id)
    registro = dict(INSTRUCTION_DICT)
    fuentes = dict(archivo=str(archivo.resolve()), ids=list(por_id),
                   modalidad="Ensayo CPU con respuestas fijas y verificadores oficiales IFEvalG")
    for etiqueta in ("completo", "sin_verificador"):
        if etiqueta == "sin_verificador":
            del registro["first_word:first_word_answer"]
        inventario = inventariar(datos, registro)
        pruebas = probar_verificadores(inventario["instancias_por_familia"], registro)
        # Se usa el método original del curso para evaluar todas las reglas en orden.
        oraculo = object.__new__(Oraculo)
        oraculo.registros = [registro]

        def evaluar(lote):
            trazas = []
            for x in lote:
                ok, regla = oraculo._verificar(x, respuestas[x["id"]])
                if not ok:
                    trazas.append(dict(id=x["id"], violo=regla))
            return Resultado((len(lote)-len(trazas))/len(lote), trazas, len(lote))

        informe = evaluar_archivo(datos, registro, evaluar)
        assert len(informe["filas"]) == len(datos) == 2
        if etiqueta == "completo":
            assert len(pruebas) == 5 and all("rechazada" in v for v in pruebas.values())
            assert informe["instancias_evaluadas"] == 2 and informe["precision_global"] == 0.5
            assert next(f for f in informe["filas"] if f["id"] == "429")["primera_regla_fallida"] == "change_case:english_capital"
        else:
            assert inventario["sin_verificador"] == {"first_word:first_word_answer":["429"]}
            assert informe["estado"] == "incompleta" and informe["precision_global"] is None
            assert informe["instancias_evaluadas"] == 1
        fuentes[etiqueta] = dict(inventario=inventario, controles=pruebas, resultado=informe)
    return fuentes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo", type=Path)
    parser.add_argument("--salida", type=Path, required=True)
    args = parser.parse_args()
    resultado = ensayar(args.archivo)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    for k in ("completo", "sin_verificador"):
        r = resultado[k]["resultado"]
        print(k, r["estado"], r["instancias_evaluadas"], "/", r["instancias_leidas"], r["precision_global"])

