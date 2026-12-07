# Crecimiento del descenso por coordenadas

Se ejecutó la función buscar del notebook de la variante en ambos modos. El fijo recorre cinco ranuras de ocho opciones; el extendido añade tres temperaturas. Inicio (6, 2, 0, 6, 3; 0,0), una pasada, semilla de evaluación 1. Cada tamaño usa un prefijo del mismo conjunto sintético (semilla 0, tres hashes adicionales por consulta). Ambos modos reciben exactamente las mismas preguntas y B = 44m, con cachés nuevas.

## Resultados

| m | Fijo (ms) | Extendido (ms) | Consultas fijo | Consultas extendido |
|---:|---:|---:|---:|---:|
| 25 | 20.23 | 19.19 | 900 | 950 |
| 50 | 38.13 | 38.72 | 1800 | 1900 |
| 100 | 85.48 | 82.94 | 3600 | 3800 |
| 200 | 142.52 | 171.83 | 7200 | 7600 |
| 400 | 318.83 | 319.52 | 14400 | 15200 |
| 800 | 475.61 | 592.15 | 28800 | 30400 |

En el modo fijo, multiplicar m por 32 multiplicó la mediana del tiempo por 23.51.
En el modo extendido, multiplicar m por 32 multiplicó la mediana del tiempo por 30.85.

Con una pasada más la inicialización se solicitan 41m resultados en el modo fijo y 44m en el extendido. La opción vigente ya está en caché en cada paso: se generan exactamente 36m y 38m resultados nuevos. Bajo un costo esperado constante por pregunta (tamaño acotado de las reglas, consultas de caché amortizadas), el trabajo crece como Θ(m) en ambos modos. El cociente temporal de referencia entre los extremos es 32. El tiempo observado incorpora gestión de memoria, cachés y ruido del sistema; no tiene por qué duplicarse exactamente al duplicar m.

El cronómetro incluye búsqueda, evaluación, registro de candidatos en memoria y contabilidad; excluye creación de instancias, escritura de archivos y validación. Se alternó el orden de los modos y de tamaños, con una corrida inicial de calentamiento por modo. La gráfica muestra medianas; el CSV conserva las cinco repeticiones. Son tiempos de CPU sintética; el complemento por pares y las mediciones del modelo en GPU corresponden a experimentos separados.

Entorno: Python 3.12.14, Windows-11-10.0.26300-SP0, Intel64 Family 6 Model 140 Stepping 1, GenuineIntel.

Reproducción: python experimentos/crecimiento_descenso.py
