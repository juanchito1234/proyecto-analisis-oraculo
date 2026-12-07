# Sustentación individual de búsqueda local

Jesús · Regla 3

Divide las ranuras en dos grupos y busca en cada grupo manteniendo fijo el otro. Devuelve la mejor configuración observada.

## Evidencia al cierre

La corrida nueva se inició en Colab con GPU Tesla T4 y Qwen3-1.7B. A las 09:54 a. m. de Colombia del 7 de diciembre, la regla 3 seguía pendiente. Por el tiempo disponible antes de las 10:00 se adjunta la reconstrucción que se alcanzó a verificar.

La reconstrucción ejecutó la regla con puntajes reales archivados de Qwen3-1.7B para las mismas 100 instancias de búsqueda de `datos_visibles.json`, a temperatura 0,0 y con semilla 1. Reprodujo **800 de 1.500 consultas**. La mejor configuración observada fue **(6, 2, 0, 6, 3)**, con **20/100**. Estado de la reconstrucción: **parcial: faltan puntajes en el archivo**.

[Datos guardados](evidencia.json) · [Captura de respaldo](captura_respaldo_qwen.png) · [Corrida nueva en Colab](https://colab.research.google.com/drive/1Yi55l8VhEY14EIE8_HDkMUccFHLkDK54#scrollTo=cRMOZKzr7AWX)
