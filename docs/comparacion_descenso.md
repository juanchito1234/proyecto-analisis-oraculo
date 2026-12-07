# Descenso fijo y descenso con temperatura

Se reconstruyeron ambos modos a partir de una sola pasada del oráculo Qwen3-1.7B, con semilla 1 y configuración inicial (6, 2, 0, 6, 3; temperatura 0,0). Los primeros cinco pasos constituyen el descenso fijo; el sexto evalúa la temperatura. Ambos modos disponen de 3800 consultas, las mismas 100 instancias de búsqueda y las mismas 87 de validación. El presupuesto es un límite superior: el modo fijo termina antes de consumirlo.

| Modo | Presupuesto de búsqueda | Consultas utilizadas | Aciertos de búsqueda | Aciertos de validación |
|---|---:|---:|---:|---:|
| Fijo, reconstruido | 3800 | 3600 | 20/100 | 20/87 |
| Extendido, una pasada | 3800 | 3800 | 20/100 | 20/87 |

Con las cinco instrucciones elegidas, las temperaturas 0,0 y 0,3 obtuvieron 20 aciertos y 0,7 obtuvo 19. Las 200 consultas adicionales permitieron evaluar las dos temperaturas nuevas. El empate conservó la temperatura inicial. Ambos modos seleccionaron exactamente la misma configuración, por lo que comparten su única medición de validación (22,99 %). La reconstrucción usa las decisiones y costos observados en la traza; no se realizaron dos corridas independientes.

## Búsqueda de una configuración mediante cambios por pares

A la pasada extendida se añadieron diez combinaciones de una instrucción alternativa y otra temperatura: 1000 consultas adicionales y 4800 acumuladas. La mejor alternativa alcanzó 18/100. La ganadora mantuvo 20/100 en búsqueda y 20/87 en validación. Las 87 consultas de validación se contabilizan aparte.

## Alcance de la comparación

El diseño propuesto de 25 preguntas de búsqueda, 87 de validación y B = 1500 es un experimento distinto. No se reportan cifras para ese diseño: los datos disponibles contienen el total de aciertos por candidato sobre 100 preguntas. Una muestra menor puede cambiar las decisiones y los candidatos posteriores. La comparación anterior utiliza las 100 preguntas efectivamente observadas.

Fuente: `resultados/juan_jose/resultado_temperatura.json`. Notebook reproducible: `notebooks/variantes/Comparacion_descenso.ipynb`. Datos de la comparación: `resultados/juan_jose/comparacion_descenso.json`.
