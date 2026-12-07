# Sustentación individual de búsqueda local

Jesús · Regla 1

La función `descenso_coordenadas()` prueba un cambio adicional de una ranura después de la pasada y lo acepta si mejora la precisión. Se conservó el tope de 1.500 consultas y se usaron las 100 instancias de búsqueda de `datos_visibles.json`, Qwen3-1.7B, temperatura 0,0 y semilla 1.

## Resultados disponibles al cierre

A las 9:54 a. m. de Colombia del 7 de diciembre de 2026, Colab con Tesla T4 registró **700 consultas confirmadas**. La mejor configuración observada fue **(6, 2, 0, 6, 3)**, con **20/100 aciertos**. Otras 100 consultas seguían reservadas y no estaban confirmadas.

Por el tiempo disponible hasta las 10:00, se adjunta el corte parcial. En ese momento, la pasada original seguía en curso y todavía no se había alcanzado el paso adicional de la regla 1.

[Salida guardada](corte_antes_de_las_10.json) · [Captura del corte](captura_corte_antes_de_las_10.png) · [Corrida en Colab](https://colab.research.google.com/drive/1Yi55l8VhEY14EIE8_HDkMUccFHLkDK54#scrollTo=cRMOZKzr7AWX)
