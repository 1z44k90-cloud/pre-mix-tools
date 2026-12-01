# PITCH · Resultado del selector causal de ventana NACF

El selector **no pasó** el criterio de reducción de error en portamentos. El p95 causal bajó 12.54% frente a 32 ms, por debajo del 15% fijado. La ventana fija de 24 ms logró una reducción de 25.78%, con mayor fluctuación en las notas graves. Se conservaron los umbrales y la regla de selección documentados antes de medir.

Se compararon 2,134 cuadros por modo a 44.1 y 48 kHz, de los cuales 1,674 se etiquetaron como sonoros en la última muestra disponible. Los tres modos estimaron los mismos 408 cuadros de portamento activo. El selector usó una llamada NACF por salto y tomó decisiones a partir de resultados anteriores.

| Resultado | 32 ms fija | 24 ms fija | Selector |
|---|---:|---:|---:|
| p95 agrupado de error causal, portamento activo | 63.23 ct | 46.93 ct | 55.30 ct |
| Reducción relativa al p95 de 32 ms | — | 25.78% | 12.54% |
| Cobertura sonora | 1,668/1,674 | 1,668/1,674 | 1,668/1,674 |
| Cuadros sonoros dentro de ±50 cents al final | 1,298 | 1,666 | 1,608 |
| Octavas erróneas | 0 | 0 | 0 |
| Falsos positivos no sonoros | 0/460 | 0/460 | 0/460 |
| p95 de fluctuación entre saltos de graves sostenidos | 0.72–1.95 ct | 1.46–2.97 ct | 0.72–1.95 ct |
| p95 de error al centro por portamento y frecuencia | 2.82–6.72 ct | 1.91–5.08 ct | 1.98–5.16 ct |
| p95 de cómputo agrupado | 240.50 µs | 186.89 µs | 232.79 µs |

Cobertura, octavas, falsos positivos y tiempo de cómputo del selector cumplieron los criterios. El p95 de cómputo del selector fue 0.968× el de 32 ms, con límite predefinido de 1.25×. Los dos ataques tardaron aproximadamente 29 y 35 ms en confirmarse con los tres modos. En el segundo portamento descendente, 24 ms y el selector confirmaron el destino en aproximadamente 21 ms frente a 31 ms de 32 ms. En los demás portamentos, los tiempos quedaron entre 20 y 25 ms para los tres modos. Cada tiempo de adquisición mide el intervalo desde el ataque o inicio de la meseta final hasta el final del segundo cuadro consecutivo dentro de ±25 cents.

El selector permaneció en 32 ms durante las notas graves sostenidas, los dos ataques y el ruido. En cada portamento hizo un cambio a 24 ms durante la rampa y regresó a 32 ms en la meseta final. En seis de las ocho combinaciones de portamento y frecuencia, entró en 24 ms entre 36 y 47 ms después del inicio. En el primer ascenso, de menor periodicidad, el cambio llegó entre 245 y 305 ms después del inicio. La demora confirma la limitación de una regla que exige tres resultados periódicos consecutivos antes de acortar ventana. El vibrato causó 19 cambios por frecuencia de muestreo con permanencias de 40–70 ms, para 54 cambios totales contando los portamentos. El p95 causal del vibrato quedó entre 24.50 y 24.55 cents con el selector, igual a 32 ms. Con 24 ms fijos fue de 18.69 a 18.74 cents. Ningún cambio necesitó la excepción por recuperación.

Los datos muestran un intercambio entre rapidez de seguimiento y estabilidad de afinación en graves. Conviene conservar 32 ms como referencia estable y mantener 24 ms como configuración candidata de baja latencia para pruebas con voces autorizadas. El selector probado queda rechazado. Una elección de ventanas para el plugin requiere corroborar los resultados con instrumentos y voces reales, estimar el efecto audible en la corrección y medir C++ con tamaños de búfer representativos en macOS Intel.

Los resultados completos por escenario y frecuencia se guardan en `f0_adaptive_results.json`, incluidas periodicidad normalizada p05 y mediana, transiciones y permanencia, precisión al centro y al final y los cinco criterios de aceptación. La periodicidad es una puntuación técnica sin calibración probabilística. El cómputo se observó una vez en Python y NumPy sobre Linux x86_64 y depende de la carga del host. Los tiempos observados describen ese entorno y el estimador offline. Cuatro pruebas verificaron causalidad por prefijo invariante, histéresis y permanencia, excepción de recuperación y una sola llamada por salto.

Ejecutar `python3 -m unittest -v` y `python3 f0_adaptive.py > f0_adaptive_results.json` con NumPy 2.3.5 y los módulos de NACF reutilizados del laboratorio anterior.
