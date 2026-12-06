# Proyecto Oráculo · Grupo 1 — Secciones de Felipe Gaviria Arango

Análisis y Diseño de Algoritmos · 2026-2 · Segunda entrega

Este documento reúne lo que el plan de trabajo asigna a Felipe, listo para integrarse al informe técnico del grupo:

| Tarea del plan | Dónde está |
|---|---|
| Contrato del modelo (codificación, éxito de una instancia, ejemplo a mano) | §1 |
| Reducción desde 3-SAT, ambos sentidos con umbral uno, tamaño, alcance | §2.2 |
| Reducción desde Cobertura Máxima (la que pide la guía) | §2.3 |
| Entregable 4: backtracking con temperatura, deducción de T y poda | §3 |
| Referencia por rondas (Successive Halving) para Jesús | §4 |
| Validación experimental (cinco o más tamaños, tiempo frente a T(n)) | §5 |
| Revisiones cruzadas (presupuesto de los tres métodos, descenso de coordenadas) | §6 |
| Corridas en GPU (oráculo real) | §3.6, §4.4 y §7 |

Código: `backtracking.py`, `successive_halving.py`, `sintetico.py`. Pruebas sin GPU: `tests/test_backtracking.py`, `tests/test_successive_halving.py`, `tests/test_notebooks_felipe.py`. Notebooks: `notebooks/backtracking_poda.ipynb` y `notebooks/successive_halving.ipynb`. Experimento: `experimentos/crecimiento_felipe.py`, cuyas salidas quedan en `resultados/felipe/`.

---

## 1 · Contrato del modelo

### 1.1 Codificación

* **Ranuras y opciones.** Una configuración es una tupla c = (c₁, …, c_d) donde la ranura s toma un índice c_s ∈ {0, …, k_s − 1}. En el proyecto d = 5 (`rol`, `estrategia`, `formato`, `estilo`, `cierre`) y k_s = 8. La variante agrega la temperatura τ ∈ T = {0,0; 0,3; 0,7}. En `entrega.json` la configuración se exporta como `{"rol": 6, "estrategia": 2, "formato": 0, "estilo": 6, "cierre": 3, "temperatura": 0.0}`.
* **Espacio.** C = {0..k₁−1} × ⋯ × {0..k_d−1} (× T en la variante), así que |C| = ∏ k_s = k^d con k opciones por ranura: 8⁵ = 32 768, y 3 · 8⁵ = 98 304 con temperatura.
* **Reglas.** Una regla ρ es un conjunto de parejas (ranura, opción). La regla **se cumple** en c si alguna de sus parejas coincide con la configuración:

  ρ(c) = 1  ⇔  ∃ (s, o) ∈ ρ : c_s = o.

  Es decir, una regla es una disyunción de elecciones de ranura. Una restricción del tipo «la opción 1 de `formato` rompe la regla» se escribe listando las opciones permitidas de esa ranura: ρ = {(formato, o) : o ≠ 1}.
* **Instancias.** Una instancia i es una lista de reglas R_i = (ρ_{i,1}, …, ρ_{i,r_i}). La instancia es **exitosa** en c si y solo si se cumplen **todas** sus reglas (todo-o-nada, como el verificador del oráculo); si falla alguna cuenta 0 y la traza informa la primera regla violada.
* **Objetivo.** Para un conjunto de n instancias, la precisión es

  Acc(c) = (1/n) · Σ_i ∏_{ρ ∈ R_i} ρ(c),

  y se busca c* = argmax_{c ∈ C} Acc(c) consultando, como mucho, B pares (configuración, instancia).

### 1.2 Relación con el oráculo real

En el oráculo del curso cada regla es una familia de `open-instruct`/IFBench (por ejemplo `last_word:last_word_sent`) que se comprueba **sobre el texto generado**. El modelo de lenguaje convierte la configuración en texto, y el verificador decide; para nosotros la función ρ(c) es una caja negra que solo se observa consultando. El contrato de §1.1 hace explícita esa función como un conjunto de parejas. A esta familia la llamamos **problema exacto generalizado** (PO-G): d ranuras y k_s opciones arbitrarias, reglas explícitas, n instancias. El oráculo real es un caso de PO-G con d = 5, k_s = 8 y reglas desconocidas; `sintetico.py` implementa PO-G para ejecutar y probar los algoritmos sin GPU.

### 1.3 Tamaño de la entrada

El tamaño de la entrada es el par (|C|, n): |C| = ∏ k_s configuraciones candidatas y n instancias (m cuando hablamos de la muestra que se evalúa por hoja). El presupuesto B es un parámetro. En PO-G, lo que crece cuando el problema se vuelve más grande es el número de ranuras d (y de opciones k_s): |C| = k^d es **exponencial en d**. Con d = 5 y k = 8 fijos, |C| es una constante y la búsqueda exhaustiva es O(n); la NP-dureza de §2 se refiere a la familia en la que d crece.

### 1.4 Ejemplo calculado a mano

Configuración c = (rol 6, estrategia 2, formato 0, estilo 6, cierre 3), temperatura 0,0. Tres instancias:

| Instancia | Reglas | Evaluación en c | Resultado |
|---|---|---|---|
| i₁ | ρ₁ = {(cierre, 3), (cierre, 6)}; ρ₂ = {(formato, 0), (formato, 4), (rol, 5)} | ρ₁: cierre = 3 ✓ ; ρ₂: formato = 0 ✓ | 1 |
| i₂ | ρ₃ = {(rol, 5)} | ρ₃: rol = 6 ≠ 5 ✗ | 0 (viola ρ₃) |
| i₃ | ρ₄ = {(estilo, 6), (estrategia, 1)}; ρ₅ = {(rol, 6), (rol, 2)} | ρ₄: estilo = 6 ✓ ; ρ₅: rol = 6 ✓ | 1 |

Acc(c) = (1 + 0 + 1)/3 = 2/3. Si se cambia solo rol a 5, i₂ pasa pero i₃ falla ρ₅ y la precisión sigue en 2/3: las ranuras no son independientes. La prueba `test_ejemplo_del_informe` reproduce exactamente este cálculo con `sintetico.exito`.

---

## 2 · Dificultad computacional

### 2.1 Versión de decisión y pertenencia a NP

**PO-G-DEC.** Dados ranuras, opciones, instancias con reglas y un umbral θ ∈ [0, 1], ¿existe c ∈ C con Acc(c) ≥ θ?

PO-G-DEC ∈ NP: el certificado es la propia configuración (d índices); verificar Acc(c) ≥ θ cuesta O(Σ_i Σ_{ρ∈R_i} |ρ|), polinomial en el tamaño de la entrada.

### 2.2 Reducción desde 3-SAT

**Construcción.** Sea φ una fórmula 3-CNF con variables x₁, …, x_N y cláusulas K₁, …, K_M.

1. Cada variable x_j es una **ranura** con dos opciones: 0 (falso) y 1 (verdadero). Así d = N y |C| = 2^N.
2. Cada literal ℓ se codifica como una pareja del contrato: x_j ↦ (x_j, 1) y ¬x_j ↦ (x_j, 0).
3. Cada cláusula se convierte en la regla formada por las parejas de sus tres literales. Para K = (x₁ ∨ ¬x₂ ∨ x₃): ρ_K = {(x₁, 1), (x₂, 0), (x₃, 1)}. Los campos del contrato que codifican las tres opciones que satisfacen la cláusula son: ranura x₁ opción 1, ranura x₂ opción 0, ranura x₃ opción 1.
4. Se crea **una instancia** con las M reglas, R = (ρ_{K₁}, …, ρ_{K_M}), y el umbral θ = 1.

**La regla pertenece al modelo.** Por la definición de §1.1, ρ_K(c) = 1 si y solo si c₁ = 1 o c₂ = 0 o c₃ = 1, que es exactamente la disyunción x₁ ∨ ¬x₂ ∨ x₃ bajo la asignación x_j = c_j. No hace falta ningún tipo de regla nuevo: la regla es una disyunción de parejas, que es lo único que el contrato permite. Lo que sí es una extensión respecto al sistema del curso es el **número de ranuras** (N en lugar de 5) y que tengan **dos opciones** en lugar de ocho; por eso la prueba vale para la familia PO-G de §1.2, no para el caso fijo con d = 5.

**Ida (φ satisfacible ⇒ Acc ≥ 1).** Sea σ una asignación que satisface φ. Tomamos c_j = σ(x_j). Cada cláusula K tiene un literal verdadero bajo σ; su pareja coincide con c, así que ρ_K(c) = 1. Se cumplen todas las reglas, la única instancia es exitosa y Acc(c) = 1.

**Vuelta (Acc ≥ 1 ⇒ φ satisfacible).** Si Acc(c) = 1, la instancia es exitosa, de modo que ρ_K(c) = 1 para toda cláusula. Entonces para cada K existe una pareja (x_j, o) ∈ ρ_K con c_j = o, que corresponde a un literal de K verdadero bajo la asignación σ(x_j) = c_j. σ satisface φ.

**Tamaño.** N ranuras con 2 opciones, una instancia y M reglas de 3 parejas: la construcción ocupa O(N + M) y se escribe en tiempo O(N + M). Como 3-SAT es NP-completo y PO-G-DEC ∈ NP, PO-G-DEC es NP-completo y la optimización PO-G es NP-difícil.

*Variante con una instancia por cláusula.* Si cada cláusula es una instancia de una sola regla, Acc(c) es la fracción de cláusulas satisfechas: con θ = 1 la equivalencia es la misma y el problema de optimización contiene a MAX-3SAT.

### 2.3 Reducción desde Cobertura Máxima (la pedida en la guía)

**Cobertura Máxima (decisión).** Universo U = {u₁, …, u_p}, colección S = {S₁, …, S_q} de subconjuntos de U, enteros k y t. ¿Existen a lo sumo k subconjuntos cuya unión tenga al menos t elementos?

**Construcción.**

1. **k ranuras**, cada una con q opciones. Elegir la opción j en la ranura s significa «la s-ésima elección es S_j». Una configuración c = (c₁, …, c_k) representa la familia {S_{c₁}, …, S_{c_k}} (con posibles repeticiones).
2. **Una instancia por elemento** u ∈ U, con una sola regla: ρ_u = {(s, j) : 1 ≤ s ≤ k, u ∈ S_j}. La regla comprueba si **alguna** elección cubre a u: ρ_u(c) = 1 ⇔ ∃ s con u ∈ S_{c_s}.
3. Umbral θ = t/p.

**Correspondencia de objetivos.** Por construcción, p · Acc(c) = |S_{c₁} ∪ ⋯ ∪ S_{c_k}|: la precisión es la cobertura dividida por p.

**Ida.** Si S_{j₁}, …, S_{j_{k'}} (k' ≤ k) cubren al menos t elementos, se toma c_s = j_s para s ≤ k' y se repite j₁ en las ranuras restantes. Repetir un subconjunto no cambia la unión, así que Acc(c) ≥ t/p.

**Vuelta.** Si Acc(c) ≥ t/p, la familia {S_{c_s}} tiene a lo sumo k subconjuntos distintos y su unión cubre al menos t elementos.

**Tamaño.** k · q opciones, p instancias y Σ_u |ρ_u| = k · Σ_j |S_j| parejas: la construcción es O(k(q + Σ_j |S_j|) + p), polinomial.

**Consecuencias.**

* Cobertura Máxima es NP-difícil, así que PO-G también lo es. La afirmación de la guía de que el problema «es isomórfico» a Cobertura Máxima se precisa así: la reducción conserva el valor del objetivo salvo el factor 1/p. Por eso también se hereda la inaproximabilidad: Feige (1998) prueba que no hay aproximación de Cobertura Máxima con razón mejor que 1 − 1/e salvo que P = NP, y por lo tanto tampoco hay una para PO-G con reglas de este tipo.
* **Presupuesto de consultas.** Si un algoritmo que solo consulta el oráculo resolviera PO-G en tiempo polinomial, también lo haría con el contrato explícito, porque cada consulta se simula en tiempo polinomial leyendo las reglas. Restringir el acceso a consultas con un tope B no hace el problema más fácil.

**Alcance (revisión de Jesús).** La conclusión de NP-dureza se limita a la familia generalizada PO-G (d ranuras y k_s opciones como parte de la entrada, reglas disyuntivas explícitas). No afirma nada sobre la instancia fija del curso (d = 5, k = 8), donde |C| es constante.

---

## 3 · Entregable 4: backtracking con poda y temperatura

### 3.1 Algoritmo

`backtracking.backtracking(evaluar, instancias, modo)` recorre en profundidad el árbol de decisiones. Un nivel por ranura, en el orden `cierre → formato → estilo → estrategia → rol`, con el orden de opciones de la primera entrega (derivado de las trazas). En el modo `original` las hojas tienen temperatura 0,0. En el modo `temperatura`, después de fijar las cinco ranuras se abre un sexto nivel con tres hojas (0,0, 0,3, 0,7). Cada hoja es una configuración completa y la temperatura se exporta en ella (`test_hojas_unicas_y_temperaturas` comprueba que no se repiten hojas y que cada trío comparte la tupla).

La evaluación de cada hoja pasa por el contador común (`Corrida.evaluar`), que reemplaza el tope de 36 configuraciones de la primera entrega. Se distingue:

| Contador | Significado |
|---|---|
| `hojas_visitadas` | hojas cuya evaluación empezó |
| `hojas_completas` / `hojas_abandonadas` | evaluadas sobre las m instancias / cortadas por la cota |
| `instancias_consultadas` | Σ k por hoja (incluye aciertos de caché) |
| `consultas_nuevas` | las que cobra el contador común (`Corrida.nuevas`) |
| `temperaturas_visitadas` | hojas visitadas por temperatura |

Parada: árbol agotado (`COMPLETA`) o `PresupuestoAgotado` (`TRUNCADA`). Una hoja interrumpida por el saldo no compite.

### 3.2 La poda por hoja es admisible

**Lema.** Sea una hoja c y una muestra fija de m instancias. Si tras evaluar k de ellas hay a aciertos, entonces Acc_m(c) ≤ (a + m − k)/m.

*Prueba.* Cada una de las m − k instancias restantes aporta a lo sumo 1 acierto (todo-o-nada), así que el total final es a lo sumo a + (m − k). ∎

**Corolario (exactitud).** Si la hoja se abandona cuando (a + m − k)/m ≤ p*, siendo p* la mejor precisión **completa** hasta ese momento, entonces Acc_m(c) ≤ p* y la hoja no puede mejorar estrictamente al incumbente. Como el incumbente solo se reemplaza ante una mejora estricta, con presupuesto suficiente el valor devuelto es max_{c∈C} Acc_m(c), el mismo de la enumeración exhaustiva.

**Por qué no se poda en nodos internos.** La cota usa los aciertos de **una** hoja. Para un nodo interno haría falta una cota sobre todas las hojas de su subárbol, y con una caja negra cambiar una ranura puede llevar cualquier instancia de 0 a 1 (en el ejemplo de §1.4, cambiar `rol` gana i₂ y pierde i₃). Sin una cota demostrada, `usar_poda_interna_heuristica=True` lanza un error.

**Verificación.** `test_poda_coincide_con_exhaustiva` enumera exhaustivamente espacios de 2⁵ y 3⁵ tuplas (con y sin temperatura, varias semillas y tamaños de lote) con resultados fijados por (configuración, instancia, semilla). La mejor precisión con poda coincide siempre con la exhaustiva, el ganador es uno de los óptimos y cada hoja queda contada como completa o abandonada. `test_presupuesto_pequeno_trunca` repite con B ∈ {0, 5, 12, 50}: la salida declara `TRUNCADA`, se gasta exactamente B y con B < m no hay ganador. La celda 6 del notebook reproduce el ensayo.

### 3.3 Deducción de T(|C|, m)

Sea k el número de opciones por ranura, d el número de ranuras, m las instancias por hoja y L el tamaño de lote. Sea T(ℓ) el trabajo de recorrer un subárbol cuya raíz está en el nivel ℓ.

* Nodo interno (ℓ < d): hace k llamadas recursivas y O(1) de trabajo propio (asignar y deshacer la opción): T(ℓ) = k · T(ℓ + 1) + c₁.
* Hoja (ℓ = d): en el peor caso evalúa las m instancias en ⌈m/L⌉ lotes; cada instancia es una consulta y el trabajo propio es O(1) por lote: T(d) = c₂ · m + c₃ · ⌈m/L⌉ ≤ c · m.

Desenrollando la recurrencia:

T(0) = k^d · T(d) + c₁ · (1 + k + ⋯ + k^{d−1}) = k^d · c · m + c₁ · (k^d − 1)/(k − 1).

Como (k^d − 1)/(k − 1) < k^d = |C|, se tiene **T(|C|, m) = Θ(|C| · m)**, y el número de consultas en el peor caso es **exactamente |C| · m**.

* Modo original: |C| = 8⁵ = 32 768 hojas; con m = 100, 3 276 800 consultas.
* Modo temperatura: el nivel d deja de ser hoja y tiene 3 hijos, así que T(d) = 3 · c · m + c₁ y T(0) = 3 · k^d · c · m + O(k^d). Con N = k^d tuplas, el peor caso pasa de N·m a **3N·m**: 98 304 hojas y 9 830 400 consultas. El orden de crecimiento es el mismo y la constante se triplica.

**Peor caso alcanzable.** Si ninguna instancia tiene éxito con ninguna configuración, el incumbente es 0 y la cota (0 + m − k)/m solo llega a 0 cuando k = m: no se abandona ninguna hoja y se consultan exactamente |C| · m pares.

**Límite del ahorro de la poda.** Una hoja solo se abandona cuando sus fallos superan m(1 − p*). Por lo tanto toda hoja cuesta al menos ⌈m(1 − p*)⌉ consultas y T ≥ |C| · m · (1 − p*). Con p* ≈ 0,2 (lo observado en el oráculo real) la poda ahorra como mucho el 20 % de las consultas; en la primera entrega ahorró el 3,2 % y en la corrida con el contador común el 2,4 % (§3.6). **La poda mejora una constante, no el orden de crecimiento.**

### 3.4 Presupuesto

Con B consultas, el número de hojas completas es a lo sumo ⌊B/m⌋. Con B_COMUN = 1 500 y m = 100 eso es 15 hojas en ambos modos, es decir, el 0,05 % del espacio original y el 0,015 % del extendido. Con el mismo B, el modo con temperatura recorre un tercio de las tuplas que recorre el original, pero mide cada una con las tres temperaturas.

### 3.5 Comparación de los dos modos con igual B (corrida sintética)

`experimentos/crecimiento_felipe.py` (función `comparacion_modos`) corre ambos modos sobre el árbol real (8 opciones por ranura), m = 100 instancias sintéticas, el mismo orden de recorrido, lote 16, semilla 1 y cada modo con su propia corrida (caché vacía). Los resultados están en `resultados/felipe/comparacion_modos.json`:

| B | Modo | Estado | Hojas visitadas | Completas | Abandonadas | Temperaturas visitadas | Instancias consultadas | Consultas nuevas | Mejor precisión | Mejor configuración |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 500 | original | TRUNCADA | 16 | 3 | 12 | 0.0: 16 | 1 452 | 1 500 | 59% | 0 · 2 · 0 · 6 · 3 · t=0.0 |
| 1 500 | temperatura | TRUNCADA | 16 | 5 | 10 | 0.0: 6, 0.3: 5, 0.7: 5 | 1 460 | 1 500 | 59% | 0 · 2 · 0 · 6 · 3 · t=0.0 |
| 20 000 | original | TRUNCADA | 219 | 12 | 206 | 0.0: 219 | 19 968 | 20 000 | 63% | 1 · 6 · 0 · 0 · 3 · t=0.0 |
| 20 000 | temperatura | TRUNCADA | 218 | 11 | 206 | 0.0: 73, 0.3: 73, 0.7: 72 | 19 932 | 20 000 | 63% | 1 · 6 · 0 · 6 · 3 · t=0.3 |

**Lectura.** Con B = 1 500 y m = 100 ningún modo pasa de 15 hojas completas posibles: el original completa 3 y abandona 12, y el extendido completa 5 y abandona 10. La hoja 16 de cada modo quedó cortada por el saldo y no compite. El modo con temperatura gasta el mismo B en 6 tuplas (cada una con sus tres temperaturas), frente a 16 tuplas del original. Con B = 20 000, el original recorre 219 tuplas y el extendido 73 tuplas × 3 temperaturas.

En el oráculo sintético la temperatura solo agrega ruido simétrico, pero con B = 20 000 el mejor del modo extendido tiene t = 0,3. Su ventaja viene de una sola semilla: con muchas hojas ruidosas, el máximo tiende a ser una hoja con suerte. **Limitación observada:** en el oráculo real, una ganadora con t > 0 debe volver a evaluarse con otras semillas antes de preferirla a la de t = 0,0. Con t = 0,0 la decodificación es determinista y la medida no depende de la semilla.

### 3.6 Corrida en GPU con el oráculo real

Colab con GPU T4, modelo Qwen3-1.7B, B_COMUN = 1 500, m = 100 instancias de búsqueda, lote 16, semilla 1, mismo orden en ambos modos y cada modo con su propia corrida. Los datos están en `resultados/felipe/comparacion_gpu.json` y en los registros del contador `resultados/presupuesto/backtracking_*.json`; las salidas completas quedaron guardadas en `notebooks/backtracking_poda.ipynb`.

| Modo | Estado | Hojas visitadas | Completas | Abandonadas | Temperaturas visitadas | Instancias consultadas | Ahorradas por la poda | Consultas nuevas | Mejor precisión (búsqueda) | Mejor configuración | Tiempo |
|---|---|---|---|---|---|---|---|---|---|---|---|
| original | TRUNCADA | 16 de 32 768 | 6 | 9 | 0.0: 16 | 1 464 | 36 | 1 500 | 20 % | 6 · 2 · 0 · 6 · 3 · t=0.0 | 2 999 s |
| temperatura | TRUNCADA | 16 de 98 304 | 11 | 4 | 0.0: 6, 0.3: 5, 0.7: 5 | 1 484 | 16 | 1 500 | 18 % | 0 · 2 · 0 · 6 · 3 · t=0.0 | 3 111 s |

**Contabilidad.** En cada modo, las instancias contadas por el backtracking más las de la hoja 16 (cortada por el saldo) suman exactamente las 1 500 consultas nuevas que cobró el contador: 1 464 + 36 y 1 484 + 16. El saldo final es 0 y el motivo de parada «presupuesto agotado». Los 100 aciertos de caché del modo original vienen de volver a evaluar la ganadora para leer sus trazas, que no cuesta consultas.

**Validación.** La ganadora del modo original obtiene **23,0 %** sobre las 87 instancias de validación, que no se usaron al buscar. Es la misma configuración de `entrega.json`, así que la entrega oficial no cambia.

**Lectura.**
* Con el mismo B, el modo con temperatura cubre 6 tuplas (5 completas con sus tres temperaturas y la sexta a medias) frente a 16 del original. Es el factor 3 de §3.3 visto en la práctica: el modo extendido no encontró la tupla de `rol = 6`, que el original visitó en la hoja 7.
* En las tuplas medidas con las tres temperaturas, 0,3 y 0,7 no superaron a 0,0: la mejor hoja del modo extendido tiene t = 0,0 (la misma tupla `rol = 0` que tuvo 18 % en el modo original). Con este B no hay evidencia de que subir la temperatura ayude.
* La poda funcionó pero ahorró poco: en el modo original las 9 hojas abandonadas se cortaron en la instancia 96, al cerrar el sexto lote de 16, y solo se ahorraron las 4 últimas de cada una (36 consultas, 2,4 %). Con p* ≈ 0,2 la cota (a + m − k)/m apenas cae por debajo del incumbente al final de la hoja, lo que confirma la cota inferior T ≥ |C|·m·(1 − p*) de §3.3.
* El costo medido fue de unos 2,0 s por consulta (2 999 s / 1 500), el valor que se usó para estimar las duraciones.

---

## 4 · Referencia por rondas: Successive Halving

### 4.1 Decisiones

| Decisión | Valor |
|---|---|
| Conjunto inicial | `conjunto_inicial(espacio, K, semilla)`: muestra reproducible de K configuraciones |
| Muestra de la ronda r | n_r = min(n₀ · 2^r, m) sobre el prefijo `instancias[:n_r]` |
| Reutilización | sí (por defecto): las n_{r−1} preguntas previas salen de la caché de la corrida y cada superviviente paga n_r − n_{r−1} nuevas. Con `reutilizar=False` cada ronda usa un bloque disjunto |
| Orden y desempate | precisión descendente; en empate gana el que aparece antes en el conjunto inicial |
| Redondeo | sobreviven ⌈\|C_r\|/2⌉ |
| Parada | queda un candidato, la muestra se topa en m, o `PresupuestoAgotado` (ronda parcial; se recomienda el líder de la última ronda completa) |

### 4.2 Costo

Con K = 2^R candidatos, la ronda r tiene K/2^r activos.

* **Sin reutilizar (fórmula de la guía).** T = Σ_{r=0}^{R−1} (K/2^r) · n₀ · 2^r = Σ_{r=0}^{R−1} K · n₀ = **K · n₀ · log₂ K**.
* **Reutilizando.** La ronda 0 cuesta K · n₀. En la ronda r ≥ 1 cada activo paga n₀ · 2^r − n₀ · 2^{r−1} = n₀ · 2^{r−1}, así que la ronda cuesta (K/2^r) · n₀ · 2^{r−1} = K · n₀/2. Total: T = K · n₀ + (R − 1) · K · n₀/2 = **K · n₀ · (R + 1)/2**.

Ambas son Θ(K log K) e independientes de m mientras n₀ · 2^{R−1} ≤ m. `test_formulas_cerradas` comprueba las dos fórmulas para R = 1..10, y `test_sintetico_gasto_igual_formula` comprueba que el gasto real del contador coincide con ellas.

*Sobre la cifra de la guía.* La guía pide demostrar que T(3840, 2) = 3840 · 2 · log₂ 3840 = 91 444 consultas «exactamente». Pero log₂ 3840 ≈ 11,907 no es entero y la expresión da 91 444,92, que no es un número de consultas. La fórmula cerrada solo es exacta cuando K es potencia de 2. Para K = 3840 hay ⌈log₂ 3840⌉ = 12 rondas con activos 3840, 1920, 960, 480, 240, 120, 60, 30, 15, 8, 4 y 2 (redondeo ⌈·/2⌉), y sumando ronda a ronda:

T = 2 · (8 · 3840 + 15 · 256 + 8 · 512 + 4 · 1024 + 2 · 2048) = 2 · 46 848 = **93 696** consultas sin reutilizar,

que es lo que devuelve `costo_teorico(3840, 2, reutilizar=False)`. Reutilizando preguntas serían 50 688. En cualquier caso el orden es Θ(|C| log |C|) e independiente de n.

### 4.3 Ensayo con cuatro candidatos

Con K = 4, n₀ = 2 y reutilización (`test_cuatro_candidatos_con_reutilizacion`), aciertos conocidos de 1, 3, 2 y 4 de cada 4 instancias:

| Ronda | Activos | n_r | Nuevas por candidato | Consultas de la ronda | Supervivientes |
|---|---|---|---|---|---|
| 0 | 4 | 2 | 2 | 8 | candidatos 1 y 2 (empate a 100 % con el 3, desempate por índice) |
| 1 | 2 | 4 | 2 | 4 | candidato 1 (75 % frente a 50 %) |

Total: 12 = K·n₀·(R+1)/2 = 4·2·3/2, con 4 aciertos de caché. Con B = 10 la ronda 1 se corta: 8 (ronda 0 completa) + 2 (gasto real de la ronda parcial) = 10, y se recomienda el líder de la ronda 0.

### 4.4 Corrida en GPU y entrega a Jesús

`notebooks/successive_halving.ipynb` corre K = 128, n₀ = 2 y m = 100. Las muestras son 2, 4, 8, 16, 32, 64 y 100 (la última topada), y el costo completo es 968 consultas, por debajo de B_COMUN = 1 500. La celda guarda `resultados/felipe/sh_traza.json` con las rondas, el saldo, los supervivientes y los **puntos de control** (consultas acumuladas, candidato recomendado y su precisión), que son los que Jesús usa para su curva de convergencia.

**Resultado en GPU** (Colab T4, Qwen3-1.7B, conjunto inicial con semilla 0, evaluación con semilla 1):

| Ronda | Activos | n_r | Nuevas por candidato | Consultas de la ronda | Saldo | Líder al cerrar la ronda | Precisión del líder |
|---|---|---|---|---|---|---|---|
| 0 | 128 | 2 | 2 | 256 | 1 244 | 5 · 5 · 2 · 2 · 2 | 50 % (n = 2) |
| 1 | 64 | 4 | 2 | 128 | 1 116 | 5 · 5 · 2 · 2 · 2 | 25 % (n = 4) |
| 2 | 32 | 8 | 4 | 128 | 988 | 4 · 2 · 5 · 4 · 2 | 25 % (n = 8) |
| 3 | 16 | 16 | 8 | 128 | 860 | 3 · 3 · 7 · 5 · 3 | 12,5 % (n = 16) |
| 4 | 8 | 32 | 16 | 128 | 732 | 4 · 0 · 0 · 4 · 1 | 15,6 % (n = 32) |
| 5 | 4 | 64 | 32 | 128 | 604 | 5 · 5 · 2 · 2 · 2 | 15,6 % (n = 64) |
| 6 | 2 | 100 | 36 | 72 | 532 | 5 · 5 · 2 · 2 · 2 | 13 % (n = 100) |

(Configuraciones en el orden rol · estrategia · formato · estilo · cierre, todas con t = 0,0.)

* **El gasto coincide con la teoría.** 968 consultas nuevas, exactamente `costo_teorico(128, 2)` con la última muestra topada en m = 100, y 768 aciertos de caché por la reutilización (Σ_{r≥1} activos_r · n_{r−1} = 6 · 128). Todas las rondas quedaron completas y sobraron 532 consultas del B común.
* **Recomendación:** 5 · 5 · 2 · 2 · 2 con 13 % en búsqueda (n = 100) y **12,6 %** en validación (87 instancias). En la ronda final venció al otro finalista por 13 % a 9 %.
* **Ruido de las primeras rondas.** El líder de la ronda 0 marcaba 50 % con solo 2 instancias y terminó en 13 %. Con n_r pequeño la precisión observada es muy ruidosa y las primeras rondas pueden descartar buenas configuraciones; por eso la garantía de §4.5 depende de la brecha entre brazos y del presupuesto total.
* **Frente al backtracking con el mismo B.** El backtracking (23,0 % en validación) superó a Successive Halving (12,6 %). El backtracking parte de un orden de opciones elegido con las trazas de la primera entrega, mientras que Successive Halving parte de 128 configuraciones al azar, así que la comparación mide también el valor de ese conocimiento previo.

### 4.5 Garantía citada

Karnin, Koren y Somekh (2013, *Almost Optimal Exploration in Multi-Armed Bandits*, ICML) prueban que Successive Halving con presupuesto total T identifica el mejor brazo con probabilidad al menos 1 − 3 log₂K · exp(−T / (8 H₂ log₂K)), donde H₂ = max_i i/Δ_(i)² y Δ_(i) es la brecha del i-ésimo mejor brazo. La medida garantizada es la precisión **esperada** sobre la distribución de instancias. La hipótesis es que cada observación es una muestra independiente de esa distribución. En nuestra implementación las instancias son un prefijo fijo de un conjunto curado y no sorteos independientes, y la reutilización hace que las rondas compartan muestras. Por eso la garantía no se aplica tal cual: describe el comportamiento esperado si las 100 instancias de búsqueda fueran una muestra aleatoria, y no se afirma como cota de nuestra corrida.

---

## 5 · Validación experimental

### 5.1 Diseño

* **Qué n varía.** Backtracking: (a) |C| = k⁵ con k = 2..6 (32, 243, 1 024, 3 125 y 7 776 hojas; tres veces más con temperatura) y m = 20 fijo; (b) m ∈ {10, 20, 40, 80, 160} con |C| = 4⁵ = 1 024 fijo. Successive Halving: K ∈ {128, 256, 512, 1 024, 2 048, 4 096}, con n₀ = 2 y m suficiente para no topar.
* **Qué queda fijo.** Orden de recorrido, lote 4, semillas {0, 1, 2} (instancias distintas por semilla) y costo fijo por consulta: el oráculo sintético hace 10 hashes por consulta para simular el costo de una generación.
* **Medición.** Tiempo de pared con `time.perf_counter`, mediana de las tres semillas, y número de consultas contadas por el oráculo. Las condiciones de ejecución quedan en `resultados/felipe/condiciones.json` y los datos crudos (todas las semillas) en los CSV.
* **Contraste.** Cada gráfica tiene dos paneles: a la izquierda, el tiempo medido en escala log-log junto a c · T(n), con c ajustado por mínimos cuadrados (la recta tiene pendiente 1 si el crecimiento coincide); a la derecha, el tiempo frente a T(n), que debe ser una recta por el origen.

### 5.2 Resultados

**Backtracking con m = 20 y |C| variable** (mediana de 3 semillas; T = |C|·m, ×3 con temperatura):

| Modo | Poda | |C| | m | T(n) = consultas peor caso | Consultas medidas | Consultas / T | Tiempo (s) | µs por unidad de T |
|---|---|---|---|---|---|---|---|---|
| original | no | 32 | 20 | 640 | 640 | 1.000 | 0.021 | 32.34 |
| original | no | 243 | 20 | 4 860 | 4 860 | 1.000 | 0.090 | 18.53 |
| original | no | 1 024 | 20 | 20 480 | 20 480 | 1.000 | 0.599 | 29.23 |
| original | no | 3 125 | 20 | 62 500 | 62 500 | 1.000 | 1.702 | 27.23 |
| original | no | 7 776 | 20 | 155 520 | 155 520 | 1.000 | 4.997 | 32.13 |
| original | sí | 32 | 20 | 640 | 608 | 0.950 | 0.022 | 33.62 |
| original | sí | 243 | 20 | 4 860 | 2 640 | 0.543 | 0.049 | 10.10 |
| original | sí | 1 024 | 20 | 20 480 | 14 172 | 0.692 | 0.366 | 17.85 |
| original | sí | 3 125 | 20 | 62 500 | 30 932 | 0.495 | 0.797 | 12.75 |
| original | sí | 7 776 | 20 | 155 520 | 63 960 | 0.411 | 1.893 | 12.17 |
| temperatura | no | 96 | 20 | 1 920 | 1 920 | 1.000 | 0.048 | 25.13 |
| temperatura | no | 729 | 20 | 14 580 | 14 580 | 1.000 | 0.329 | 22.56 |
| temperatura | no | 3 072 | 20 | 61 440 | 61 440 | 1.000 | 2.114 | 34.41 |
| temperatura | no | 9 375 | 20 | 187 500 | 187 500 | 1.000 | 4.692 | 25.02 |
| temperatura | no | 23 328 | 20 | 466 560 | 466 560 | 1.000 | 14.019 | 30.05 |
| temperatura | sí | 96 | 20 | 1 920 | 1 388 | 0.723 | 0.028 | 14.71 |
| temperatura | sí | 729 | 20 | 14 580 | 6 164 | 0.423 | 0.205 | 14.06 |
| temperatura | sí | 3 072 | 20 | 61 440 | 27 224 | 0.443 | 0.812 | 13.21 |
| temperatura | sí | 9 375 | 20 | 187 500 | 62 676 | 0.334 | 2.535 | 13.52 |
| temperatura | sí | 23 328 | 20 | 466 560 | 150 332 | 0.322 | 4.553 | 9.76 |

Pendiente log-log del tiempo frente a T(n) (1 = mismo orden de crecimiento): original = 1.02; original + poda = 0.85; temperatura = 1.03; temperatura + poda = 0.94.

**Backtracking con |C| = 4⁵ y m variable** (mediana de 3 semillas; T = |C|·m, ×3 con temperatura):

| Modo | Poda | |C| | m | T(n) = consultas peor caso | Consultas medidas | Consultas / T | Tiempo (s) | µs por unidad de T |
|---|---|---|---|---|---|---|---|---|
| original | no | 1 024 | 10 | 10 240 | 10 240 | 1.000 | 0.300 | 29.27 |
| original | no | 1 024 | 20 | 20 480 | 20 480 | 1.000 | 0.657 | 32.07 |
| original | no | 1 024 | 40 | 40 960 | 40 960 | 1.000 | 0.820 | 20.02 |
| original | no | 1 024 | 80 | 81 920 | 81 920 | 1.000 | 2.372 | 28.95 |
| original | no | 1 024 | 160 | 163 840 | 163 840 | 1.000 | 4.682 | 28.58 |
| original | sí | 1 024 | 10 | 10 240 | 5 418 | 0.529 | 0.143 | 13.93 |
| original | sí | 1 024 | 20 | 20 480 | 14 172 | 0.692 | 0.454 | 22.17 |
| original | sí | 1 024 | 40 | 40 960 | 31 688 | 0.774 | 0.607 | 14.82 |
| original | sí | 1 024 | 80 | 81 920 | 69 136 | 0.844 | 2.123 | 25.92 |
| original | sí | 1 024 | 160 | 163 840 | 144 844 | 0.884 | 3.707 | 22.63 |
| temperatura | no | 3 072 | 10 | 30 720 | 30 720 | 1.000 | 0.883 | 28.73 |
| temperatura | no | 3 072 | 20 | 61 440 | 61 440 | 1.000 | 2.077 | 33.81 |
| temperatura | no | 3 072 | 40 | 122 880 | 122 880 | 1.000 | 2.656 | 21.61 |
| temperatura | no | 3 072 | 80 | 245 760 | 245 760 | 1.000 | 8.287 | 33.72 |
| temperatura | no | 3 072 | 160 | 491 520 | 491 520 | 1.000 | 17.156 | 34.90 |
| temperatura | sí | 3 072 | 10 | 30 720 | 13 134 | 0.428 | 0.500 | 16.27 |
| temperatura | sí | 3 072 | 20 | 61 440 | 27 224 | 0.443 | 1.041 | 16.94 |
| temperatura | sí | 3 072 | 40 | 122 880 | 70 192 | 0.571 | 1.611 | 13.11 |
| temperatura | sí | 3 072 | 80 | 245 760 | 167 952 | 0.683 | 5.160 | 21.00 |
| temperatura | sí | 3 072 | 160 | 491 520 | 360 620 | 0.734 | 12.397 | 25.22 |

Pendiente log-log del tiempo frente a T(n) (1 = mismo orden de crecimiento): original = 0.98; original + poda = 1.16; temperatura = 1.06; temperatura + poda = 1.16.

**Successive Halving con n₀ = 2 y K variable** (mediana de 3 semillas):

| Reutiliza | K | Rondas | T teórico | Consultas medidas | Tiempo (s) | µs por consulta |
|---|---|---|---|---|---|---|
| no | 128 | 7 | 1 792 | 1 792 | 0.053 | 29.66 |
| no | 256 | 8 | 4 096 | 4 096 | 0.103 | 25.26 |
| no | 512 | 9 | 9 216 | 9 216 | 0.232 | 25.22 |
| no | 1024 | 10 | 20 480 | 20 480 | 0.547 | 26.72 |
| no | 2048 | 11 | 45 056 | 45 056 | 1.206 | 26.76 |
| no | 4096 | 12 | 98 304 | 98 304 | 2.850 | 28.99 |
| sí | 128 | 7 | 1 024 | 1 024 | 0.027 | 26.60 |
| sí | 256 | 8 | 2 304 | 2 304 | 0.061 | 26.56 |
| sí | 512 | 9 | 5 120 | 5 120 | 0.136 | 26.64 |
| sí | 1024 | 10 | 11 264 | 11 264 | 0.313 | 27.82 |
| sí | 2048 | 11 | 24 576 | 24 576 | 0.683 | 27.79 |
| sí | 4096 | 12 | 53 248 | 53 248 | 1.517 | 28.50 |

Pendiente log-log del tiempo frente a T: sin reutilizar = 1.00; reutilizando = 1.02.

Condiciones: Python 3.14.2, Windows-11-10.0.26200-SP0, 10 hashes por consulta, lote 4, semillas [0, 1, 2]; duración total 354.4 s.

![Backtracking, |C| variable](../resultados/felipe/backtracking_C.png)

![Backtracking, m variable](../resultados/felipe/backtracking_m.png)

![Successive Halving](../resultados/felipe/successive_halving.png)

### 5.3 Lectura

* **Consultas: coincidencia exacta.** Sin poda, las consultas medidas son exactamente |C|·m (3|C|·m con temperatura) en las 60 corridas, y en Successive Halving coinciden con K·n₀·log₂K o K·n₀·(log₂K + 1)/2 en las 36 corridas. La deducción de §3.3 y §4.2 se cumple sin error.
* **Tiempo: mismo orden de crecimiento.** La pendiente log-log del tiempo frente a T(n) está entre 0,98 y 1,06 sin poda y entre 1,00 y 1,02 en Successive Halving. El costo por unidad de T se mantiene en el mismo rango (unos 20–35 µs en este equipo) mientras T crece casi 50 veces. Las oscilaciones de un punto a otro vienen del equipo (portátil con otros procesos), no del algoritmo, y por eso se reporta la mediana de tres semillas.
* **La poda ahorra una fracción, no un orden.** Con poda, las consultas quedan entre el 32 % y el 95 % de T. En las 60 corridas con poda se cumple consultas/T ≥ 1 − p*, la cota inferior de §3.3. El ahorro crece con |C| (más hojas vistas, incumbente más alto) y baja con m (con muestras pequeñas el incumbente se infla por ruido y la poda corta antes). Las pendientes con poda (0,85–1,16) se apartan de 1 porque la fracción ahorrada cambia con el tamaño, pero siempre queda entre (1 − p*)·T y T, así que el crecimiento sigue siendo Θ(|C|·m).
* **Alcance.** Son tiempos de CPU con un oráculo sintético de costo fijo por consulta. En GPU el costo por consulta es de unos 2 s, en lugar de microsegundos; como el tiempo es (costo por consulta) × (consultas), la forma del crecimiento es la misma y cambia solo la constante.

---

## 6 · Revisiones cruzadas

* **Los tres métodos originales respetan B con el mismo criterio** (paso 4 del plan de Juan José). `tests/test_presupuesto.py::test_tres_busquedas` ejecuta la celda de búsqueda de backtracking, descenso y genético con B ∈ {0, 1, 13, 25} y un contador externo. En los tres casos las consultas nuevas coinciden con las generaciones reales y con B, el saldo final es 0, el motivo de parada es «presupuesto agotado» y solo hay ganador si alcanzó a completarse una evaluación. La celda nueva de backtracking pasa la misma prueba.
* **Descenso de coordenadas: cada paso cambia una sola coordenada** (paso 7 de Juan José). En `notebooks/descenso_coordenadas.ipynb`, cada candidato es `{**actual, slot: op}`: se copia la configuración actual y se cambia solo la ranura `slot`. La actualización `actual[slot] = mejor_op` también modifica una sola ranura por paso. ✔

  El modo extendido con temperatura está en dos notebooks: `descenso_extendido` en `notebooks/variantes/descenso_coordenadas_temperatura.ipynb` y `buscar` en `notebooks/variantes/Comparacion_descenso.ipynb`. En los dos, cada candidato es `{**actual, coordenada: valor}` y la base solo se actualiza en la coordenada del paso. Además de leer el código, se ejecutaron ambas funciones con el contador común y el oráculo sintético (6 semillas, 1 a 3 pasadas, 20 instancias). En los 4 128 candidatos revisados, cada configuración difiere de la base de su paso en una sola coordenada, que es la del paso, y la base cambia como mucho en esa coordenada. Para validar la comprobación se inyectó un cambio de dos coordenadas y la revisión lo detectó (1 260 fallas). ✔

  También se comprobó que en empate se conserva la opción actual (comparación estricta), que la temperatura se recorre al final con las cinco instrucciones fijas y que una evaluación interrumpida queda marcada como incompleta en el registro de `buscar`.
* **Curvas del genético** (paso 7 de Jesús). Las curvas aún no están en el repositorio; la referencia por rondas que necesitan (`sh_traza.json` y los puntos de control) ya está preparada (§4.4).

## 7 · Corridas en GPU

Las celdas que consultan el modelo real se ejecutaron en Colab con GPU T4 (diciembre de 2026) y sus salidas quedaron guardadas en los notebooks:

1. `notebooks/backtracking_poda.ipynb`, secciones 4 a 6: ambos modos con B_COMUN = 1 500 (≈ 50 min cada uno), validación de la ganadora y verificación de la poda en CPU. Resultados en `resultados/felipe/comparacion_gpu.json` y `resultados/presupuesto/backtracking_*.json` (§3.6).
2. `notebooks/successive_halving.ipynb`, secciones 4 a 6: ensayo con cuatro candidatos, corrida con K = 128 (968 consultas) y validación. Resultados en `resultados/felipe/sh_traza.json` y `resultados/presupuesto/successive_halving-*.json` (§4.4).

No se ejecutó la sección 7 · La entrega del notebook de backtracking: `entrega.json` ya tiene la configuración oficial y la ganadora de esta corrida es la misma. La lógica de esas celdas también está probada sin GPU: `tests/test_notebooks_felipe.py` ejecuta las mismas celdas con el oráculo sintético.

## Referencias

* Feige, U. (1998). A threshold of ln n for approximating set cover. *Journal of the ACM*, 45(4), 634–652.
* Karnin, Z., Koren, T. y Somekh, O. (2013). Almost optimal exploration in multi-armed bandits. *ICML*.
* Karp, R. M. (1972). Reducibility among combinatorial problems. En *Complexity of Computer Computations*.
* Documento del proyecto semestral ADAG1 2026-2 y plan de trabajo del Grupo 1.
