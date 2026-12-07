# Crecimiento al variar el catálogo

Complementa el barrido de preguntas de analisis.md. Se mantienen cinco ranuras y 20 preguntas por candidato; k varía entre 2 y 8. La configuración inicial contiene ceros, válidos en todos los catálogos. Cada pareja de modos usa los mismos datos y presupuesto. El tamaño total es C = k⁵ en el modo fijo y C = 3k⁵ en el extendido.

| k | Tuplas k⁵ | Fijo (ms) | Extendido (ms) | Consultas fijo / extendido |
|---:|---:|---:|---:|---:|
| 2 | 32 | 2.86 | 4.21 | 120 / 160 |
| 3 | 243 | 4.90 | 4.89 | 220 / 260 |
| 4 | 1024 | 7.50 | 8.41 | 320 / 360 |
| 5 | 3125 | 6.74 | 8.57 | 420 / 460 |
| 6 | 7776 | 11.60 | 11.10 | 520 / 560 |
| 7 | 16807 | 11.12 | 13.04 | 620 / 660 |
| 8 | 32768 | 16.56 | 18.00 | 720 / 760 |

Una pasada genera m[1+5(k−1)] consultas nuevas en el fijo y dos lotes adicionales de m en el extendido. En el ensayo, el espacio base aumentó de 32 a 32 768 tuplas, mientras las consultas aumentaron de 120 a 720 (fijo) y de 160 a 760 (extendido). El descenso visita vecinos de una configuración. A m fijo, el conteo crece con k, equivalente a la raíz quinta del espacio base. El tiempo también incluye el costo de verificar las reglas sintéticas, que pueden contener más opciones al crecer k.

Las mediciones en bruto están en descenso_C.csv y mediciones.csv. comparacion_modos.json contiene las medianas, rangos y consultas de ambos barridos. condiciones.json documenta el diseño. Ejecutar python experimentos/crecimiento_descenso.py y luego python experimentos/catalogo_descenso.py desde la raíz.
