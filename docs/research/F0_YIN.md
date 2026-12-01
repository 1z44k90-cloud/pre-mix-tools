# PITCH · YIN frente a autocorrelación normalizada

Se evaluaron los detectores sobre los mismos **4,074 cuadros por algoritmo** de los PR #11 y #12. Se reutilizaron el corpus, los marcos causales de 32 ms con salto de 10 ms, las frecuencias de muestreo de 44.1 y 48 kHz y el rango F0 de 60 a 800 Hz. La autocorrelación normalizada (NACF) se importa sin cambios.

El candidato YIN calcula la diferencia cuadrática con ancho de integración fijo, aplica la normalización acumulativa CMNDF y selecciona el primer mínimo local con CMNDF ≤ 0.15. Refina el retardo con interpolación parabólica de la diferencia sin normalizar. El score \(1-\mathrm{CMNDF}\) indica periodicidad relativa y carece de calibración probabilística. El candidato devuelve un motivo explícito si se abstiene, sin recurrir al mínimo global. La presente implementación cubre los pasos centrales de diferencia, normalización, umbral e interpolación. La referencia original también estudia refinamiento temporal. [De Cheveigné y Kawahara, 2002](https://www.ee.columbia.edu/~dpwe/papers/deChevK02-yin.pdf)

| Resultado | NACF | YIN |
|---|---:|---:|
| PR #11, cuadros sonoros dentro de ±50 cents | 966/970 | 968/970 |
| PR #11, falsos positivos en ruido blanco y silencio | 0/388 | 0/388 |
| PR #11, p95 de vibrato al centro del cuadro | 1.6204–1.6239 ct | 8.0883–8.1052 ct |
| PR #11, adquisición del salto a ±10 cents | ≈32 ms | ≈32 ms |
| PR #12, vocales sostenidas dentro de ±50 cents | 2,328/2,328 | 2,263/2,328 |
| PR #12, portamentos dentro de ±50 cents al centro del cuadro | 388/388 | 388/388 |
| PR #12, errores a ±50 cents de un múltiplo de octava | 0 | 65 |
| PR #12, p95 de portamento activo al centro del cuadro | 3.8684–4.2345 ct | 22.0878–22.5124 ct |
| PR #12, p95 de portamento activo frente a la última muestra disponible | 53.4160–54.8557 ct | 72.7304–73.1303 ct |
| PR #12, rezago mediano en portamentos activos | 15.985–16.027 ms | 21.762–21.848 ms |
| PR #12, destino del portamento confirmado durante dos cuadros seguidos | ≈32 ms | ≈32 ms |

Los 65 errores de YIN fueron de una octava superior en la vocal sintética /u/ a 146.83 Hz. Los mínimos en torno a medio período cruzaron el umbral dentro de esa vocal. Para esos cuadros el candidato siguió reportando periodicidad alta por construcción y la puntuación no distingue que el período se estimó a la mitad. En PR #11, YIN omitió un cuadro del salto por frecuencia de muestreo, frente a dos de NACF. Ambos estimaron correctamente los 388 cuadros con fundamental débil o ausente dentro de ±50 cents.

Los tiempos de los portamentos conservan los dos ejes del PR #12. La precisión centrada compara con la frecuencia en el centro del cuadro, mientras que la precisión de disponibilidad compara con el último dato que el cuadro puede usar. El rezago deriva de dividir el error firmado de disponibilidad por la pendiente conocida. La confirmación del destino se mide desde el comienzo de la meseta hasta el final del segundo cuadro dentro de ±10 cents. Estos datos caracterizan al estimador causal. La latencia audible requiere medir el plugin con su búfer y el host.

La mediana de los p95 de cómputo por escenario rondó 198–226 µs para NACF y 222–225 µs para YIN según el corpus, en una ejecución de Python 3.12 y NumPy 2.3.5 sobre Linux x86_64. La medición excluye síntesis, preparación del cuadro y la segunda pasada de diagnóstico. YIN usa dos FFT reales directas y una inversa para su diferencia de integración fija. Los dos prototipos asignan memoria. El costo en C++ con buffers preasignados y en macOS Intel queda por medir.

**Decisión experimental.** Mantener NACF como línea base para el prototipo. Una hipótesis adaptativa acotada consiste en usar un umbral de 0.10 solo cuando el mínimo elegido tiene cerca del doble de su retardo otro mínimo con CMNDF ≤ 0.02. Comparar esa variante una vez sobre ambos corpus y sobre vocales reservadas fuera del ajuste. Criterio inicial de éxito: recuperar al menos 60 de los 65 errores de /u/, conservar 0 falsos positivos y evitar más de un hop adicional hasta el destino. El objetivo principal de esa prueba es el error de octava. El rezago de portamento sigue siendo un criterio aparte. El corpus sintético no valida rendimiento sobre voces humanas.

Ejecutar `python3 -m unittest -v` y `python3 f0_yin_compare.py > f0_yin_results.json` en el directorio de los módulos `f0_compare.py`, `f0_lab.py` y `f0_vowel_glides.py`, con NumPy 2.3.5. Los seis tests verifican diferencia FFT frente a la fórmula directa, tonos, fundamentales débiles/ausentes, abstenciones, número y emparejamiento de cuadros, y preservación de resultados NACF.
