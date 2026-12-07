# Manual técnico de UCB1 y del algoritmo genético

Grupo 1 ADAG1 · Segunda entrega del Proyecto Oráculo

## Reproducción

Con Python 3.10 o superior y Matplotlib, desde la raíz del repositorio:

```powershell
python -m unittest discover -s tests -v
python experimentos_oraculo.py --crecimiento
```

El primer comando prueba operadores, presupuesto, muestras nuevas, particiones y referencias. El segundo ejecuta ambos experimentos en CPU y guarda la evidencia en `entregas/ensayo_sintetico`. El simulador utiliza identificadores de las particiones visibles y recompensas binarias generadas por código. Las tablas indican si sus cifras provienen del simulador o del modelo del curso.

Para medir el modelo del curso, abre cada notebook en Colab con GPU T4, cambia `MODO` a `real` y ejecuta todas las celdas. Si el repositorio no está en la sesión, usa **Archivos → Carga archivos al almacenamiento de sesión** para colocar en `/content` los archivos de la raíz: `algoritmos_busqueda.py`, `experimentos_oraculo.py`, `ayudas.py`, `oraculo.py`, `datos_visibles.json` y `presupuesto.py`. Las celdas preparan los verificadores y usan `Qwen/Qwen3-1.7B`, temperatura 0,0, semilla 1, lote GPU máximo de 16 y hasta 384 tokens por salida. Las mediciones se escriben en `entregas/ensayo_real` dentro de la sesión de Colab. En un entorno que ya tenga el modelo, CUDA y los verificadores del curso configurados, el comando equivalente es `python experimentos_oraculo.py --modo real`. [Notebook de UCB1](../notebooks/ucb1.ipynb) · [Notebook del genético](../notebooks/genetico.ipynb)

### Protocolo común

- Se cuenta una generación por configuración completa, instancia y semilla. Una petición repetida aumenta el contador de caché. El saldo se reserva antes de generar y un lote mayor puede quedar parcial. Cada corrida abre una caché temporal nueva del oráculo.
- Semilla de candidatos 0 y de barajado 17. Se usan 100 filas de búsqueda. De las 87 filas reservadas visibles, 30 quedan para seguimiento y 57 para validación de cierre. Los tres lotes tienen identificadores disjuntos. Las métricas de seguimiento y cierre se calculan al terminar la búsqueda y sus costos se registran por separado.
- Las nuevas corridas de convergencia usan `presupuesto.Corrida` para el genético, descenso fijo y Successive Halving. El adaptador traduce al formato de los algoritmos los resultados, incluidos los lotes parciales. Las búsquedas usan `B_COMUN` y guardan registros individuales de búsqueda, seguimiento y validación en la carpeta `presupuesto` de la salida. UCB1 y las mediciones sintéticas de crecimiento conservan su contador original.
- El descenso fijo conserva la configuración inicial y el límite de una pasada de la referencia del repositorio. Successive Halving usa la referencia de esta comparación. Los puntos de partida de los tres métodos se guardan en el JSON.

### Consultar una corrida guardada en Colab

En la primera celda de `genetico.ipynb`, cambia `MODO` a `archivo` y selecciona `resultado.json` al ejecutar. El selector acepta también el nombre original de un JSON consolidado o de un registro individual. El notebook lee los totales de consultas, el presupuesto, la caché, el saldo y los puntajes disponibles. Si el archivo incluye puntos de seguimiento, reconstruye la gráfica. El contenido completo queda en `RESULTADO`. La lectura funciona en CPU y omite la carga del modelo y las evaluaciones. [Notebook del genético](../notebooks/genetico.ipynb)

El JSON de la comparación reúne el genético con contador común y las referencias históricas de descenso fijo y Successive Halving. La procedencia de cada método aparece en la tabla. [Descargar resultado.json](../entregas/comparacion_genetico_contador_comun/resultado.json)

## Entregable 2 · UCB1

Se sortean 8 brazos del catálogo de 32 768 configuraciones a temperatura 0,0. Ambas políticas tienen $B=160$. Tras una observación por brazo, UCB1 selecciona el brazo que maximiza $\bar x_i + \sqrt{2\ln(t)/n_i}$, donde $t$ es el total de observaciones nuevas. El control uniforme asigna $B/K=20$ a cada uno. Ambos eligen por la media final y desempatan por el índice menor.

Cada brazo usa el mismo prefijo de instancias barajadas en las dos políticas. Avanza un lugar por observación y sale de la selección si agota las 100 filas disponibles. La capacidad total de 800 supera (B). Cada recompensa es 1 cuando se cumplen todas las reglas y 0 si falla alguna. Los aciertos de caché quedan fuera de las muestras de UCB1. El barrido de (K) índices da (O(BK)) para la selección y (O(K)) para el estado de brazos, además de lote de entrada, trazas y caché. Los prefijos compartidos y el muestreo sin reemplazo justifican interpretar el gráfico como una comparación empírica.

En la prueba controlada, los brazos empiezan con recompensas 0 y 1. Tras dos consultas, la bonificación es igual, por lo que se selecciona el brazo 1. Si devuelve 0, su media pasa a (1 + 0) / 2 = 0,5 y la del brazo 0 queda en 0. La prueba también verifica que la suma de muestras es el total de generaciones nuevas.

### Resultado real en Colab con Tesla T4

La corrida terminó el 6 de diciembre de 2026, hora de Colombia, con 160 consultas nuevas por política y 57 consultas adicionales de validación por ganador. El notebook de Colab conserva la tabla y la curva originales. El JSON que escribió la corrida quedó en el almacenamiento temporal de la sesión y no se recuperó tras la desconexión. [Salida guardada de UCB1 en Colab](https://colab.research.google.com/drive/1horIo2kD8tHZXcHJjO-er9rhFIcKEJ35)

| Brazo | UCB1 muestras | UCB1 aciertos | Uniforme muestras | Uniforme aciertos |
|---:|---:|---:|---:|---:|
| 0 | 18 | 1 | 20 | 1 |
| 1 | 23 | 3 | 20 | 3 |
| 2 | 23 | 3 | 20 | 3 |
| 3 | 18 | 1 | 20 | 1 |
| 4 | 21 | 2 | 20 | 2 |
| 5 | 18 | 1 | 20 | 1 |
| 6 | 18 | 1 | 20 | 1 |
| 7 | 21 | 2 | 20 | 2 |
| **Total** | **160** | **14** | **160** | **14** |

Los brazos 1 y 2 empataron en media dentro de cada política, con 3/23 en UCB1 y 3/20 en uniforme. El desempate por índice eligió el brazo 1 en ambas, con configuración `(6, 5, 6, 5, 2)` en orden rol, estrategia, formato, estilo y cierre, a temperatura 0,0. Ambos ganadores lograron **6/57 (10,5 %)** en el mismo lote reservado visible. UCB1 desplazó consultas hacia los brazos 1 y 2, con el mismo total de aciertos de búsqueda y la misma precisión final que el uniforme.

### Evidencia sintética por brazo

| Brazo | UCB1 muestras | UCB1 aciertos | Uniforme muestras | Uniforme aciertos |
|---:|---:|---:|---:|---:|
| 0 | 16 | 1 | 20 | 1 |
| 1 | 18 | 2 | 20 | 2 |
| 2 | 16 | 1 | 20 | 1 |
| 3 | 16 | 1 | 20 | 1 |
| 4 | 16 | 1 | 20 | 1 |
| 5 | 48 | 20 | 20 | 6 |
| 6 | 14 | 0 | 20 | 0 |
| 7 | 16 | 1 | 20 | 1 |
| Total | 160 | 27 | 160 | 13 |

Los dos métodos eligieron el brazo 5 y obtuvieron 17/57 (29,8 %) en validación. En este ensayo UCB1 concentró consultas en el brazo de mayor media observada y consiguió 27 recompensas de búsqueda frente a 13. Los dos obtuvieron la misma precisión final al elegir la misma configuración. [Traza y parámetros](../entregas/ensayo_sintetico/resultados_ucb1.json) · [Curvas de asignación](../entregas/ensayo_sintetico/ucb1.png)

### Replicación sintética con 30 semillas

En un ensayo sintético pareado con 30 semillas y 160 consultas por política, UCB1 acumuló 26,83 aciertos de búsqueda en promedio frente a 19,43 del reparto uniforme y ganó en las 30 semillas. En las 57 instancias de validación, las medias fueron 21,73 y 21,27 aciertos. Hubo 29 empates y 1 victoria de UCB1. El beneficio se observó principalmente en búsqueda sintética. La corrida real de Colab mantuvo el empate de 6/57 en validación.

[Datos por semilla](../entregas/cierre_ucb1_genetico/ucb1_semillas.json) · [Gráfica](../entregas/cierre_ucb1_genetico/ucb1_semillas.png)

## Entregable 3 · Genético y convergencia

Población 12, élite 2, torneo 3, cruce uniforme, mutación por ranura 0,2, paciencia 8, máximo 50 generaciones y hasta diez intentos por plaza. El gen mutado se sortea entre 0 y 7 y puede conservar su valor. Se separa la semilla 0 del sorteo inicial de la semilla 0 de los operadores para poder fijar la población al reproducir. El lote fijo ahora es un prefijo de 25 instancias barajadas. En la primera entrega se tomaban las primeras 25 del archivo y se limitaban 60 configuraciones; la segunda usa un contador de 1 500 generaciones. La élite y los hijos duplicados reutilizan su evaluación, y solo los candidatos con las 25 recompensas pueden actualizar el incumbente.

Con $P$ individuos, élite $E$, torneo de tamaño $T$, $s$ ranuras y hasta $A$ intentos por plaza, ordenar cuesta $O(P\log P)$ por generación. Crear $P-E$ hijos cuesta a lo sumo $O((P-E)A(T+s))$. Cada intento usa dos torneos, un cruce y una aplicación de mutación. Con $u_g$ evaluaciones completas nuevas en la generación $g$ y $m=25$, el gasto sin reutilizaciones parciales es $m\sum_g u_g$, más las generaciones efectivas del último lote parcial si aplica. Contar y consultar la caché del lote requiere $O(Pm)$ por generación. El costo GPU depende del modelo y del texto generado por instancia.

El descenso fijo compara vecinos que cambian una sola ranura, sobre las mismas 25 filas, y mantiene la opción actual en empate. Halving empieza con 48 candidatos, retiene la mitad superior redondeada hacia arriba y usa prefijos de 12, 25, 50, 75 y 100 observaciones, con 100 también en las dos rondas finales. Sus rankings usan igual prefijo dentro de cada ronda y desempate lexicográfico. Cobra solo el incremento de muestra. Una ronda parcial conserva el recomendado de la última ronda completa.

Los puntos solicitados son 25, 150, 300, 600, 900, 1 200 y 1 500 consultas nuevas. Cada punto conserva el recomendado disponible al alcanzar ese costo. Si un método se detiene antes, la gráfica termina en el gasto real. Los puntos iniciales en los que Halving todavía no ha completado una ronda quedan sin candidato. Las curvas muestran precisión en las mismas 30 filas de seguimiento, por lo que pueden bajar al cambiar el candidato. La evaluación final usa otras 57 filas.

### Genético con el contador común y referencias históricas

El genético se volvió a ejecutar en Kaggle con `presupuesto.Corrida`, una Tesla T4 y Qwen/Qwen3-1.7B a temperatura 0,0. Para descenso fijo y Successive Halving se reutilizaron las mediciones de la corrida anterior. Los JSON coinciden en el modelo declarado, las semillas, los puntos de partida y los identificadores de las 100 instancias de búsqueda, las 30 de seguimiento y las 57 de validación. Se conservaron los registros del contador común para las tres etapas del genético. El tope de búsqueda fue de 1 500 consultas nuevas en las dos ejecuciones.

Tras una interrupción se recuperaron 766 respuestas confirmadas de búsqueda. El registro interrumpido conserva 9 reservas sin respuesta confirmada. La reanudación reutilizó las respuestas confirmadas y aplicó el contador común durante la búsqueda y las dos etapas de medición. [Registro de la interrupción](../entregas/comparacion_genetico_contador_comun/genetico_registro_interrumpido.json)

| Método | Procedencia | Búsqueda / tope | Consultas nuevas de seguimiento | Validación final | Parada |
|---|---|---:|---:|---:|---|
| Genético | Contador común | 1 500 / 1 500 | 120 | 7/57 (12,3 %) | Presupuesto |
| Descenso fijo | Histórica | 900 / 1 500 | 60 | 9/57 (15,8 %) | Límite de una pasada |
| Successive Halving | Histórica | 1 413 / 1 500 | 90 | 10/57 (17,5 %) | Un superviviente |

Cada método usó otras 57 consultas nuevas para validar. Las configuraciones seleccionadas fueron Genético `(3, 5, 0, 5, 1)`, Descenso fijo `(0, 2, 0, 6, 3)` y Successive Halving `(5, 5, 2, 2, 2)`, en el orden rol, estrategia, formato, estilo y cierre.

El genético obtuvo 4/25 en la primera generación y cerró con 6/25 como mejor puntaje de búsqueda tras 6 generaciones. En seguimiento alcanzó 4/30 a las 300 consultas y terminó con 1/30. En la validación común, genético, descenso fijo y Successive Halving consiguieron 7, 9 y 10 aciertos, respectivamente. El desempeño observado corresponde a los lotes y puntos de partida de esta corrida.

[JSON de la corrida](../entregas/comparacion_genetico_contador_comun/resultado.json) · [Gráfica de seguimiento](../entregas/comparacion_genetico_contador_comun/genetico.png) · [Registros del contador](../entregas/comparacion_genetico_contador_comun/presupuesto) · [Sesión de Kaggle](https://www.kaggle.com/code/jesusdvidmiliansaza/notebook24280d874a/edit)

### Primera corrida real en Kaggle

Estas cifras se obtuvieron antes de integrar `presupuesto.Corrida`. El JSON original documenta esa ejecución.

La comparación terminó el 6 de diciembre de 2026, hora de Colombia, con `Qwen/Qwen3-1.7B` a temperatura 0,0. Se usó una Tesla T4 de la sesión `GPU T4 x2`, con Python 3.13.16 y PyTorch 2.11.0+cu130. Se verificaron el tope de 1 500 consultas por método, los 30 ejemplos de seguimiento y los 57 de validación. Los identificadores de búsqueda, seguimiento y validación eran disjuntos. [Trazas originales](../entregas/resultados_kaggle/resultados_genetico.json) · [Resumen verificado](../entregas/resultados_kaggle/resumen_genetico.json) · [Curva de seguimiento](../entregas/resultados_kaggle/genetico.png) · [Notebook para Kaggle](../notebooks/genetico_kaggle.ipynb)

| Método | Consultas de búsqueda / tope | Consultas nuevas de seguimiento | Validación final | Parada |
|---|---:|---:|---:|---|
| Genético | 1 500 / 1 500 | 120 | 7/57 (12,3 %) | Presupuesto |
| Descenso fijo | 900 / 1 500 | 60 | 9/57 (15,8 %) | Límite de una pasada |
| Successive Halving | 1 413 / 1 500 | 90 | 10/57 (17,5 %) | Un superviviente |

Cada método usó 57 consultas adicionales para la validación. Los ganadores fueron `(3, 5, 0, 5, 1)` para el genético, `(0, 2, 0, 6, 3)` para descenso fijo y `(5, 5, 2, 2, 2)` para Successive Halving, en el orden rol, estrategia, formato, estilo y cierre.

En el genético, el mejor puntaje de búsqueda pasó de 4/25 en la primera generación a 6/25 en la tercera, tras 800 consultas. El puntaje se mantuvo hasta agotar el presupuesto en la sexta generación. En seguimiento, el recomendado obtuvo 4/30 a las 300 consultas y 1/30 al final. Successive Halving logró la mayor precisión final observada, con un acierto más que descenso fijo y tres más que el genético. Descenso fijo consumió 600 consultas de búsqueda menos que el genético. Los puntajes internos de búsqueda se obtuvieron con tamaños de muestra distintos, por lo que la comparación final usa el lote común de 57 filas.

El JSON consolidado y la gráfica original se descargaron de la sesión interactiva de Kaggle y se conservaron en el repositorio. [Editor privado de Kaggle](https://www.kaggle.com/code/jesusdvidmiliansaza/notebook66f6906592/edit)

### Antecedente de la corrida en Colab

Colab solo admitió una sesión activa. El notebook genético se ejecutó en un segundo kernel de Jupyter dentro del entorno T4 que había preparado UCB1. Se confirmaron 1 500 consultas de búsqueda del genético y al menos 325 del descenso fijo. Colab desconectó el entorno antes de recuperar el resultado completo. La comparación real se completó después en Kaggle. [Notebook del genético en Colab](https://colab.research.google.com/drive/1FVV8DI1_-djw2pJUcP8wMDPiMSowUZ1s)

En un nuevo intento el 6 de diciembre de 2026, hora de Colombia, Colab volvió a rechazar la asignación de una T4 por el límite de uso de GPU. El intento terminó antes de ejecutar celdas y no produjo nuevas mediciones.

### Cotejo de las referencias

Se ejecutó la función del notebook de descenso fijo del repositorio y la referencia de Kaggle con la misma configuración inicial, una pasada y el mismo lote de 25 instancias. Con diez semillas sintéticas coincidieron la secuencia de vecinos, sus puntajes, la configuración final y el gasto de 900 consultas. El lote de 100 de la referencia documentada corresponde a otro protocolo.

Con los mismos 48 candidatos y diez semillas sintéticas, la referencia de Kaggle y successive_halving.py eligieron la misma configuración en 10/10 pruebas. Kaggle usa prefijos 12, 25, 50, 75 y 100, y conserva el desempate lexicográfico. El módulo del repositorio con n₀ = 12 usa 12, 24, 48, 96 y 100, desempata por índice inicial y se detiene al alcanzar la muestra máxima. Los gastos fueron 1 413 y 1 452 consultas, respectivamente. Las cifras reales de §5.9 corresponden a la variante histórica de Kaggle.

El refinamiento por familia de fallos quedó fuera de los experimentos de esta entrega. El análisis de las trazas se conservó para orientar futuras pruebas de vecinos, incluido un posible barrido de la ranura de cierre.

[Registro del cotejo](../entregas/cierre_ucb1_genetico/cotejo_referencias.json)

### Evidencia sintética de convergencia

| Método | Consultas nuevas / tope | Consultas de seguimiento nuevas | Validación final | Parada |
|---|---:|---:|---:|---|
| Genético | 1 500 / 1 500 | 120 | 16/57 (28,1 %) | Presupuesto |
| Descenso fijo | 900 / 1 500 | 60 | 26/57 (45,6 %) | Límite de una pasada |
| Successive Halving | 1 413 / 1 500 | 30 | 32/57 (56,1 %) | Un superviviente |

El genético subió de 9/25 en la primera generación a 15/25 en la cuarta. El mejor puntaje se mantuvo hasta agotar el presupuesto en la sexta. En seguimiento llegó a 11/30 con un candidato intermedio y terminó en 9/30. Una mejora sobre el lote de búsqueda puede cambiar el ganador sin mejorar sus resultados en un lote reservado. La tabla mide los tres métodos con el mismo tope, distintos puntos de partida y criterios de parada. Las 57 generaciones de validación por método se cobran aparte. [Traza de generaciones, rondas y puntos](../entregas/ensayo_sintetico/resultados_genetico.json) · [Convergencia](../entregas/ensayo_sintetico/genetico.png)

## Ensayo de crecimiento

Se midieron 5 tamaños y 5 semillas por algoritmo con Python 3.10 en Windows. Para UCB1 varía $K$ entre 4, 8, 16, 32 y 64 con $B=512$. Para el genético varía $P$ en los mismos tamaños con cuatro generaciones, cuatro instancias por candidato y presupuesto $16P$. El cronómetro incluye la evaluación sintética, el contador y las trazas. La gráfica superpone las medianas con $K$ y $P\log_2P$ escalados al primer punto. Las duraciones reflejan el trabajo total de este ensayo en CPU. [Datos crudos y condiciones](../entregas/ensayo_sintetico/crecimiento.json) · [Gráfica de crecimiento](../entregas/ensayo_sintetico/crecimiento.png)

### Pendientes log-log con variación del presupuesto

Para el ensayo anterior de tamaño, la pendiente medida al variar K fue 0,26 para UCB1. En el genético fue 1,06 frente a P y 0,76 frente a P·log₂(P). Una pendiente 1 frente a la referencia indica proporcionalidad. El tiempo medido incluye evaluación simulada, caché y trazas, además de la selección u ordenamiento.

Con K = 8 para UCB1 y P = 12 con lote de 4 para el genético, se varió B entre 32 y 512 consultas, con cinco semillas y siete repeticiones por semilla. Ambos métodos agotaron cada B. Las pendientes log-log del tiempo frente a B fueron 1,05 para UCB1 y 1,15 para el genético, frente a la referencia lineal de pendiente 1. Se midió búsqueda en CPU con un contador en memoria. En el genético se elevó la paciencia a 50 para aislar el efecto del presupuesto.

Reproduce la comparación pareada, el ensayo por presupuesto y el cotejo con `python experimentos/cierre_ucb1_genetico.py`. [Tiempos crudos y pendientes](../entregas/cierre_ucb1_genetico/crecimiento_presupuesto.json) · [Gráfica](../entregas/cierre_ucb1_genetico/crecimiento_presupuesto.png)

## Revisiones para el equipo

### Verificadores y denominador de prueba

En un ensayo controlado de la celda de cobertura con tres filas y dos identificadores de regla conocidos, una fila tenía además una regla sin registro. El código identificó el identificador faltante y dejó dos filas evaluables de tres. El resumen actual reporta la cantidad excluida, pero publica la precisión sobre las filas restantes sin un estado explícito de corrida incompleta. La ruta de entrada también puede filtrar las filas marcadas como descartadas antes de contar la cobertura. Para el cierre, Juan José debe contar las familias sobre todas las filas leídas, mantener una fila por instancia y marcar la corrida como incompleta si falta un verificador. Las reglas y el denominador del archivo privado siguen pendientes de verificación con el archivo real. [Notebook actual de evaluación](../notebooks/evaluacion.ipynb)

### Backtracking con temperatura

Al ejecutar la función de poda por hoja del notebook sobre cuatro hojas sintéticas de seis instancias, en lotes de dos, la poda y el exhaustivo obtuvieron 4/6 de precisión máxima. Una hoja se abandonó antes de evaluarla por completo. Si dos hojas empatan, abandonar una hoja cuya cota iguala el incumbente conserva el mejor valor; el desempate depende del orden de recorrido. La comparación de Felipe debe verificar el caso de presupuesto truncado y el árbol extendido. Para (N) tuplas y (m) instancias, el peor caso pasa de (Nm) a (3Nm), con 32 768 frente a 98 304 hojas para las cinco ranuras del curso. [Notebook actual de backtracking](../notebooks/backtracking_poda.ipynb)

### Alcance de la NP-dureza

En la familia exacta generalizada con un número variable de ranuras y reglas que pueden leer sus elecciones, se puede representar cada variable de 3-SAT con una ranura binaria y cada cláusula con una instancia. Para $(x_1 \lor \neg x_2 \lor x_3)$ se acepta si los índices elegidos cumplen $x_1=1$, $x_2=0$ o $x_3=1$. Una asignación satisfactoria logra precisión 1. En sentido inverso, precisión 1 implica que todas las cláusulas aceptan la asignación codificada. Se construyen $n$ ranuras y $m$ reglas de tres literales, con tamaño polinómico. Es necesario declarar que el predicado de disyunción sobre índices está permitido en esa familia.

En Cobertura Máxima, $q$ ranuras seleccionan hasta $q$ conjuntos, admitiendo repetir una selección. Una instancia por elemento puntúa 1 si alguna selección lo cubre. Con $N$ elementos, cubrir al menos $h$ equivale a lograr precisión $h/N$. Las tablas de incidencia y las opciones se codifican en espacio polinómico. Las dos reducciones se refieren al problema exacto de tamaño variable. La instancia fija del curso tiene cinco ranuras, y el contrato de su verificador tendría que implementar esas reglas para aplicar la misma construcción.

## Sustentación de UCB1 y del algoritmo genético

1. Define una consulta y muestra la actualización a mano de la media del brazo 1. En T4, UCB1 hizo 23 consultas a ese brazo y el uniforme hizo 20. Ambos eligieron esa configuración tras el desempate y acertaron 6 de 57 instancias.
2. Usa dos padres conocidos para mostrar de dónde sale cada gen y cómo la élite y los duplicados ahorran generaciones. En la corrida con contador común, el mejor puntaje de búsqueda del genético fue 6/25 con 1 500 consultas en 6 generaciones.
3. Distingue búsqueda, seguimiento y cierre. Presenta los aciertos sobre las mismas 57 instancias y explica qué costo de búsqueda tuvo cada método.
4. Durante la discusión grupal, explica el umbral de la reducción y la pérdida de garantía de optimalidad al truncar la enumeración.
