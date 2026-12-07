"""Ejecutar después de crecimiento_descenso.py. Conserva las mediciones previas de m."""
import csv
import json
import platform
import tempfile
from statistics import median
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from crecimiento_descenso import SALIDA, INICIO, cargar_descenso, generar_instancias, medir, RANURAS

MODOS = ("fijo", "extendido")
KS = (2,3,4,5,6,7,8)
M = 20

def guardar_json(nombre, datos):
    (SALIDA/nombre).write_text(json.dumps(datos,ensure_ascii=False,indent=2),encoding="utf8")

def resumir(filas, eje):
    resumen = []
    for valor in sorted({int(f[eje]) for f in filas}):
        for modo in MODOS:
            grupo = [f for f in filas if int(f[eje])==valor and f["modo"]==modo]
            tiempos = [1000*float(f["segundos"]) for f in grupo]
            resumen.append({eje:valor,"modo":modo,"mediana_ms":median(tiempos),
                            "min_ms":min(tiempos),"max_ms":max(tiempos),
                            "consultas":int(grupo[0]["consultas"]),"repeticiones":len(grupo)})
    return resumen

def graficar(resumen):
    # Ticks equidistantes en k equivalen a representar el eje horizontal en C_base^(1/5).
    im=Image.new("RGB",(1120,640),"white")
    d=ImageDraw.Draw(im)
    def texto(pos,txt,tam,anchor="la"):
        try: font=ImageFont.truetype("arial.ttf",tam)
        except OSError: font=ImageFont.load_default(size=tam)
        d.text(pos,txt,font=font,fill="#19343c",anchor=anchor)
    texto((45,24),"Descenso por coordenadas al ampliar el catálogo",31)
    texto((45,78),"CPU · 20 preguntas por candidato · mediana de cinco repeticiones",20)
    ymax=max(f["mediana_ms"] for f in resumen)*1.15
    X=lambda k: 125+(k-2)*148
    Y=lambda t: 482-318*t/ymax
    for i in range(6):
        t=ymax*i/5
        d.line((110,Y(t),1040,Y(t)),fill="#d7dfe1")
        texto((97,Y(t)),f"{t:.1f}",16,"rm")
    texto((65,128),"Tiempo (ms)",17)
    for k in KS:
        texto((X(k),504),str(k),18,"mt")
        texto((X(k),544),str(k**5),15,"mt")
    texto((64,503),"k",16);texto((32,543),"k⁵",16)
    texto((560,590),"Opciones por ranura (k) y tuplas de cinco instrucciones (k⁵)",18,"mt")
    for i,(modo,color) in enumerate(zip(MODOS,("#23578a","#a24b1d"))):
        puntos=[(X(f["k"]),Y(f["mediana_ms"])) for f in resumen if f["modo"]==modo]
        d.line(puntos,fill=color,width=4)
        for x,y in puntos:d.ellipse((x-4,y-4,x+4,y+4),fill=color)
        x=730+i*150
        d.line((x,126,x+27,126),fill=color,width=4);texto((x+33,126),modo,16,"lm")
    im.save(SALIDA/"descenso_C.png")

def main():
    buscar=cargar_descenso()
    inicial=dict.fromkeys(RANURAS,0)|{"temperatura":0.0}
    filas=[]
    with tempfile.TemporaryDirectory() as tmp:
        for k in KS:
            datos=generar_instancias(M,opciones=k,semilla=0)
            for rep in range(6):
                for modo in (MODOS if rep%2 else MODOS[::-1]):
                    f=medir(buscar,modo,datos,rep,tmp,k,inicial)
                    if rep:
                        filas.append(dict(k=k,C_base=k**5,C=k**5*(3 if modo=="extendido" else 1),**f))
    with (SALIDA/"descenso_C.csv").open("w",encoding="utf8",newline="") as file:
        w=csv.DictWriter(file,fieldnames=list(filas[0]));w.writeheader();w.writerows(filas)
    with (SALIDA/"mediciones.csv").open(encoding="utf-8-sig") as file:
        barrido_m=list(csv.DictReader(file))
    resumen=resumir(filas,"k")
    graficar(resumen)
    guardar_json("comparacion_modos.json",dict(barrido_m=resumir(barrido_m,"m"),barrido_catalogo=resumen))
    guardar_json("condiciones.json",dict(evaluador="OraculoSintetico",hardware="CPU",hashes_por_consulta=3,
        semilla_datos=0,semilla_evaluacion=1,pasadas=1,repeticiones=5,validacion_cronometrada=False,
        persistencia_cronometrada=False,barrido_m=dict(k=8,inicial=INICIO,origen="mediciones.csv"),
        barrido_catalogo=dict(k=KS,m=M,inicial=inicial,B="(5k+4)m",python=platform.python_version(),
        plataforma=platform.platform(),calentamientos_por_modo_y_k=1)))
    nota=["# Crecimiento al variar el catálogo","",
          "Complementa el barrido de preguntas de analisis.md. Se mantienen cinco ranuras y 20 preguntas por candidato; k varía entre 2 y 8. La configuración inicial contiene ceros, válidos en todos los catálogos. Cada pareja de modos usa los mismos datos y presupuesto. El tamaño total es C = k⁵ en el modo fijo y C = 3k⁵ en el extendido.","",
          "| k | Tuplas k⁵ | Fijo (ms) | Extendido (ms) | Consultas fijo / extendido |","|---:|---:|---:|---:|---:|"]
    for a,b in zip(resumen[::2],resumen[1::2]):
        nota.append(f"| {a['k']} | {a['k']**5} | {a['mediana_ms']:.2f} | {b['mediana_ms']:.2f} | {a['consultas']} / {b['consultas']} |")
    nota.extend(["","Una pasada genera m[1+5(k−1)] consultas nuevas en el fijo y dos lotes adicionales de m en el extendido. En el ensayo, el espacio base aumentó de 32 a 32 768 tuplas, mientras las consultas aumentaron de 120 a 720 (fijo) y de 160 a 760 (extendido). El descenso visita vecinos de una configuración. A m fijo, el conteo crece con k, equivalente a la raíz quinta del espacio base. El tiempo también incluye el costo de verificar las reglas sintéticas, que pueden contener más opciones al crecer k.",
                 "","Las mediciones en bruto están en descenso_C.csv y mediciones.csv. comparacion_modos.json contiene las medianas, rangos y consultas de ambos barridos. condiciones.json documenta el diseño. Ejecutar python experimentos/crecimiento_descenso.py y luego python experimentos/catalogo_descenso.py desde la raíz."])
    (SALIDA/"analisis_catalogo.md").write_text("\n".join(nota)+"\n",encoding="utf8")
    assert len(filas)==70 and all(f["repeticiones"]==5 for f in resumen)
    print("70 mediciones del catalogo verificadas.")

if __name__=="__main__":
    main()

