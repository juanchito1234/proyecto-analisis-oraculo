# Proyecto Oráculo · Grupo 1 (ADAG1)

Análisis y Diseño de Algoritmos · 2026-B

Búsqueda de una **configuración de prompt** (un índice de 0 a 7 para cada una de las ranuras `rol`, `estrategia`, `formato`, `estilo` y `cierre`, más la temperatura) que maximice la fracción de instancias que cumplen **todas** sus restricciones verificables, consultando un oráculo que ejecuta un modelo de lenguaje en GPU. El espacio tiene 8⁵ = 32 768 configuraciones con temperatura 0.0.

## Identificación

| Campo | Dato |
|---|---|
| Grupo / subproyecto | ADAG1 · Grupo 1 · Proyecto Oráculo |
| Integrantes | Felipe Gaviria Arango, Jesús David Milián Saza, Juan José Serna Pérez |
| Semana de entrega | 6 |
| Repositorio | https://github.com/juanchito1234/proyecto-analisis-oraculo.git |
| Rama o versión entregada | `main` |
| Informe técnico | [Informe final de la segunda entrega](output/docx/Informe_Proyecto_Oraculo_ADAG1_cierre_unificado.docx) |

## Configuración entregada

Está en `entrega.json` y proviene de **backtracking con poda** y **descenso de coordenadas**:

```json
{
 "grupo": "Grupo 1",
 "config": {"rol": 6, "estrategia": 2, "formato": 0, "estilo": 6, "cierre": 3, "temperatura": 0.0},
 "semana": 6
}
```

Es la **mejor configuración encontrada**, no un óptimo global probado: la búsqueda visitó 36 de 32 768 configuraciones (0,11 %).

## Algoritmos implementados

| Algoritmo | Notebook de búsqueda | Configuración (rol · estrategia · formato · estilo · cierre) | Búsqueda | Validación (n = 87) |
|---|---|---|---|---|
| Backtracking con poda por cota superior | `notebooks/backtracking_poda.ipynb` | 6 · 2 · 0 · 6 · 3 | 20,0 % (n = 100) | 23,0 % |
| Descenso de coordenadas | `notebooks/descenso_coordenadas.ipynb` | 6 · 2 · 0 · 6 · 3 | 20,0 % (n = 100) | 23,0 % |
| Algoritmo genético | `notebooks/genetico.ipynb` | 4 · 3 · 7 · 5 · 0 | 16,0 % (n = 25) | 9,2 % |

Las precisiones de búsqueda no son comparables entre sí (cada algoritmo usó un lote y un punto de partida distintos); la validación sí. Con 87 instancias, diferencias de pocos puntos no son estadísticamente concluyentes. El análisis completo está en el informe.

## Estructura del repositorio

```
.
├── README.md
├── entrega.json                     # configuración oficial (backtracking y descenso de coordenadas)
├── output/docx/                     # informe final enlazado arriba
├── resultados/juan_jose/            # traza de temperatura y comparación de modos
├── entregas/
│   ├── resultados_kaggle/           # trazas y curva del genético
│   ├── comparacion_genetico_contador_comun/
│   ├── cierre_ucb1_genetico/        # presupuestos, semillas y controles
│   ├── entrega_backtracking_poda.json      # mejor configuración para backtracking con poda
│   ├── entrega_descenso_coordenadas.json   # mejor configuración para descenso de coordenadas
│   └── entrega_genetico.json               # mejor configuración para genético
├── oraculo.py                       # caja negra del curso (se consulta, no se abre)
├── ayudas.py                        # cargar modelo y datos, dividir, ver_prompt, entrega
├── datos_visibles.json              # 450 instancias: 100 búsqueda, 87 validación, 263 descartadas
└── notebooks/
    ├── evaluacion.ipynb             # evaluación unificada sobre los datos de prueba
    ├── backtracking_poda.ipynb      # búsqueda que justifica entrega.json
    ├── descenso_coordenadas.ipynb
    ├── genetico.ipynb
    ├── genetico_kaggle.ipynb        # corrida del genético en Kaggle T4
    ├── ucb1.ipynb                   # UCB1 frente a reparto uniforme
    ├── variantes/
    │   ├── descenso_coordenadas_temperatura.ipynb
    │   └── Comparacion_descenso.ipynb
    └── successive_halving.ipynb     # referencia por rondas (Felipe) para la comparación de Jesús
```

Archivos de la segunda entrega de Felipe:

```
├── backtracking.py                  # árbol original y extendido con temperatura, poda por hoja
├── successive_halving.py            # eliminación por rondas con el contador común
├── sintetico.py                     # contrato explícito y oráculo sintético (sin GPU)
├── docs/informe_felipe.md           # contrato, reducciones (3-SAT y Cobertura Máxima), T(n), resultados
├── experimentos/crecimiento_felipe.py
├── resultados/felipe/               # CSV, gráficas y comparación de modos (sintéticos)
└── tests/                           # test_backtracking.py, test_successive_halving.py, test_notebooks_felipe.py
```

## Entorno

- **Lenguaje:** Python 3.10 o superior (probado en Google Colab).
- **Hardware:** GPU NVIDIA T4 (Colab: *Entorno de ejecución ▸ Cambiar tipo de entorno de ejecución ▸ T4 GPU*). Sin GPU no se puede cargar el modelo.
- **Modelo:** `Qwen/Qwen3-1.7B` en fp16 (alias `qwen17b`), modo de pensamiento apagado, `max_new_tokens = 384`.
- **Dependencias:** `torch`, `transformers`, `accelerate`, `nltk`, `spacy` (con `en_core_web_sm`), `emoji`, `langdetect`, `immutabledict`, `pandas`, `scipy`, `matplotlib`, `tqdm`.
- **Verificadores:** repositorio `allenai/open-instruct` clonado en `/content/open-instruct` (lo exige `oraculo.py`). Para familias de restricciones nuevas, el notebook de evaluación intenta cargar también `allenai/IFBench`.

Los notebooks instalan lo que falta en su primera celda.

## Cómo ejecutar

**Evaluar la configuración entregada (no requiere editar nada):**

1. Clonar el repositorio en Colab con GPU T4 y abrir `notebooks/evaluacion.ipynb`.
2. Colocar el archivo de prueba en el repositorio (mismo formato que `datos_visibles.json`); el notebook lo detecta solo.
3. *Entorno de ejecución ▸ Ejecutar todo*.

El notebook valida `entrega.json`, evalúa esa configuración con `semilla = 1` y temperatura 0.0, compara las tres propuestas y guarda `resultados_evaluacion.json`. Si no encuentra datos de prueba, corre en **modo ensayo** con las instancias de validación visibles y lo declara; ese resultado no es la evaluación final.

**Revisión de cobertura para Jesús.** El inventario se imprime antes de cargar el modelo. Para elegir un archivo concreto, establecer la variable de entorno `ORACULO_ARCHIVO_PRUEBA` con la ruta del JSON antes de la sección 3. En el resumen, `oficial.filas` tiene una fila por instancia de entrada. La precisión global queda en `null` si falta un verificador. Una fila pendiente identifica todas las reglas faltantes.

Para repetir el control en Colab, desde la raíz del proyecto y después de la celda de entorno, ejecutar `!PYTHONPATH=/content/open-instruct python tests/ensayo_evaluacion.py /content/prueba.json --salida resultados/ensayo_evaluacion.json` con el archivo local de dos instancias (IDs 429 y 428) subido a esa ruta. Usa respuestas fijas y los verificadores oficiales en CPU. El control retira un verificador solo en una copia del registro. Jesús puede contrastar ambos resultados y los cinco pares válido/inválido en el JSON.

**Reproducir una búsqueda con presupuesto común.** En Colab, subir `presupuesto.py` a `/content` o clonar el proyecto en `/content/ADA-2026-2-GP01`. Ejecutar las celdas en orden. Cada ejecución de la celda del algoritmo inicia su propia corrida con caché vacía. Cambiar `B_COMUN` en el módulo para cambiar el límite de los tres métodos y reiniciar el kernel si ya se importó.

**Ejemplo para Felipe y Jesús.** Con el oráculo y los datos ya cargados, una petición repetida se sirve desde la caché de la corrida. Si el lote supera el saldo, el contador procesa solo las instancias nuevas que caben y avisa mediante una excepción. Cada método conserva su mejor candidato completo.

```python
from presupuesto import Corrida, PresupuestoAgotado

corrida = Corrida("ejemplo", oraculo, B=10)
config = {k: 0 for k in ("rol", "estrategia", "formato", "estilo", "cierre")}
config["temperatura"] = 0.0
mejor = None
try:
    r = corrida.evaluar(config, busqueda[:10], semilla=1)
    mejor = (r.precision, config)
    corrida.evaluar(config, busqueda[:1], semilla=1)    # 1 acierto de caché
    corrida.evaluar(config, busqueda[10:11], semilla=1) # saldo cero
except PresupuestoAgotado:
    pass
corrida.terminar(mejor, "ejemplo terminado")
if mejor is not None:
    corrida.validar(mejor[1], n=5)                     # cuenta separada
print(corrida.ruta)
```

**Revisión de Felipe.** Desde la raíz, ejecutar `python -m unittest discover -s tests -p test_presupuesto.py -v`. Las pruebas usan un oráculo simulado con contador independiente. Para revisar corridas de GPU, abrir los tres JSON de `resultados/presupuesto/` y comparar B, consultas nuevas, aciertos de caché, saldo y motivo de parada. En una corrida terminada normalmente, B es la suma de consultas nuevas y saldo. Un error de generación puede dejar reservas sin confirmar, que el registro distingue de las generaciones comprobadas. En Colab, descargar estos JSON antes de cerrar la sesión.

**Entregable 4 de Felipe (backtracking con temperatura y Successive Halving).**

- Pruebas sin GPU (poda frente a enumeración exhaustiva, truncado con B pequeño, árbol extendido, traza de Successive Halving y las celdas nuevas de los notebooks):

  ```
  python -m unittest discover -s tests -p "test_*.py" -v
  ```

- Validación experimental (cinco o más tamaños, tiempo medido frente a T(n), oráculo sintético en CPU): `python experimentos/crecimiento_felipe.py` (requiere `matplotlib`). Escribe en `resultados/felipe/`.
- En Colab con GPU: `notebooks/backtracking_poda.ipynb` (secciones 4 y 5: modo original y modo con temperatura con el mismo `B_COMUN`; la sección 6 verifica la poda en CPU) y `notebooks/successive_halving.ipynb` (K = 128, n₀ = 2, 968 consultas). Guardan `resultados/felipe/comparacion_gpu.json` y `resultados/felipe/sh_traza.json`.
- Deducciones, reducciones y resultados: `docs/informe_felipe.md`.

**Inspeccionar un prompt sin generar texto:**

```python
from ayudas import cargar_datos, dividir, ver_prompt
busqueda, validacion = dividir(cargar_datos())
config = {"rol": 6, "estrategia": 2, "formato": 0, "estilo": 6, "cierre": 3, "temperatura": 0.0}
print(ver_prompt(config, busqueda[0]))
```

## Reproducibilidad

- Temperatura 0.0 (decodificación *greedy*) y `semilla = 1` en todas las evaluaciones: con la misma configuración e instancias el resultado es determinista.
- Semillas de los algoritmos: `random.seed(0)` en backtracking, descenso y genético.
- Datos: `datos_visibles.json` ya trae la partición (`busqueda`, `validacion`, `descartada`); `dividir` la lee sin sorteos.
- Verificación básica de corrección: `entrega.json` es validado por `evaluacion.ipynb` (un entero de 0 a 7 por ranura y temperatura en {0.0, 0.3, 0.7}), y `ver_prompt` permite revisar el texto exacto que recibe el modelo.

## Límites conocidos

- La búsqueda de backtracking quedó truncada por presupuesto (36 configuraciones); no hay garantía de optimalidad global.
- El genético buscó sobre 25 instancias, por lo que su precisión de búsqueda tiene mucha incertidumbre.
- La validación comparte familias de restricciones con la búsqueda; el test privado puede incluir familias nuevas.
- En la primera entrega solo se exploró la temperatura 0.0. El árbol extendido con temperatura (`backtracking.py`, modo `temperatura`) ya se corrió en GPU con B_COMUN = 1 500: recorrió 6 tuplas frente a 16 del modo original, y las temperaturas 0.3 y 0.7 no superaron a 0.0 (ver `docs/informe_felipe.md`, §3.6).
- El manual técnico e informe se entregan como documentos aparte.

## Reproducción desde un entorno limpio (paso 6)

El 6 de diciembre de 2026 se exportó la revisión `e47ca70` a una carpeta nueva y se creó un entorno virtual con Python 3.12.14 en Windows. Los experimentos escribieron sus salidas en esa copia. Para repetirlos, ejecutar desde la raíz con el entorno activo. En una sesión sin pantalla, usar el backend `Agg` de Matplotlib (en PowerShell, `$env:MPLBACKEND='Agg'`).

```text
python -m pip install matplotlib pillow pandas nltk absl-py langdetect immutabledict
python -m unittest discover -s tests -p "test_*.py" -v
python experimentos_oraculo.py --modo sintetico --variante todo --crecimiento
python experimentos/cierre_ucb1_genetico.py
python experimentos/crecimiento_descenso.py
python experimentos/catalogo_descenso.py
python experimentos/crecimiento_felipe.py
```

| Comprobación | Resultado en esta reproducción |
|---|---|
| Pruebas automáticas | Pasaron las 32 pruebas en 154,8 segundos, incluidas las de presupuesto y las celdas de los notebooks de Felipe con evaluador sintético. |
| UCB1 y reparto uniforme, oráculo sintético | Ambos consumieron 160/160 consultas y obtuvieron 17/57 en validación. |
| Comparación sintética con B = 1500 | Genético consumió 1500 consultas, descenso fijo 900 y Successive Halving 1413. |
| Crecimiento del descenso | Con m de 25 a 800, las consultas pasaron de 900 a 28 800 en el fijo y de 950 a 30 400 en el extendido. El tiempo mediano aumentó por factores de 32,26 y 33,07. El ensayo de catálogo verificó 70 mediciones. |
| Crecimiento de Felipe | Se regeneraron las tres gráficas y sus CSV en 440.2 segundos. Se registraron 60 mediciones al variar el catálogo de backtracking, 60 al variar la muestra y 36 para Successive Halving. |
| Registro de verificadores | Con el archivo local de dos instancias y `open-instruct` en la revisión `c1342e9`, se evaluaron 2/2 con un acierto. Al retirar un verificador, quedó 1/2 evaluada y la corrida se marcó incompleta. El comando figura en la sección de evaluación. |
| Descenso sobre datos del oráculo real | Al ejecutar las celdas de [comparación](notebooks/variantes/Comparacion_descenso.ipynb) con la traza guardada, ambos modos obtuvieron 20/100 en búsqueda y 20/87 en validación. El fijo utilizó 3600 consultas y el extendido 3800. El complemento por pares añadió 1000 consultas. |

Las cifras de precisión del oráculo real proceden de la traza de la entrega. Queda pendiente repetir la generación del modelo en una sesión nueva de Colab o Kaggle con GPU y, para el test privado, disponer del archivo del docente.


## Referencias

- Documento del proyecto semestral ADAG1 2026-2 y guía de primera entrega.
- README, `oraculo.py` y `ayudas.py` del repositorio del curso (DanielMelo404/Proyecto-Oraculo-AyD).
- Chang y Chen, *Naive Prompt Optimization: Rethinking the Need for Complex Prompt Search*, 2026 (citado en el README del curso).