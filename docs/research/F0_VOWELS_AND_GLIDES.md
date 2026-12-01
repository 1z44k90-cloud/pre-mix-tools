# PITCH · Vocales sintéticas y portamentos

Comparativa offline entre los detectores del PR #11 con **2,716 cuadros idénticos por detector**. Se conservaron ventanas causales de 32 ms y saltos de 10 ms a 44.1 y 48 kHz. Cada vocal sintética /a/, /i/ y /u/ se sostiene durante un segundo en cuatro frecuencias de 82.41, 146.83, 246.94 y 369.99 Hz. Los dos portamentos de /a/ recorren 110 a 330 Hz y viceversa, lineales en cents durante 600 ms con una meseta de 200 ms en cada extremo. La síntesis usa hasta 24 armónicos con fases fijas y una envolvente espectral de tres formantes.

| Resultado | Cruces por cero | Autocorrelación normalizada |
|---|---:|---:|
| Cobertura en vocales sostenidas | 2,328/2,328 | 2,328/2,328 |
| Vocales sostenidas dentro de ±50 cents | 582/2,328 | 2,328/2,328 |
| Vocales sostenidas, p95 por escenario al centro del cuadro | 0.0161–5,637.5406 ct | 0.0015–0.0322 ct |
| Portamentos dentro de ±50 cents al centro del cuadro | 0/388 | 388/388 |
| Portamentos activos, p95 al centro del cuadro | 3,370.6839–3,465.8209 ct | 3.8684–4.2345 ct |
| Portamentos activos, p95 contra la última muestra disponible | 3,415.0208–3,421.4941 ct | 53.4160–54.8557 ct |
| Errores próximos a múltiplos enteros de 1,200 cents, ±50 cents | 517 | 0 |
| Portamentos, llegada a ±10 cents durante dos cuadros seguidos | Sin adquisición | ≈32 ms después de llegar a la meseta |

En los 232 cuadros de portamento activo, la autocorrelación mostró un rezago mediano de 15.985–16.027 ms por escenario y frecuencia de muestreo. La cifra deriva del error firmado al final del cuadro dividido por la pendiente conocida del portamento. El cálculo incluye estimaciones acertadas al centro dentro de ±50 cents. Los cruces por cero tuvieron cero cuadros aptos para esa métrica. Los fallos mayores a la banda de un múltiplo de octava se reflejan en el error en cents.

La interfaz intercambiable recibe muestras inmutables con la frecuencia de muestreo y el final exclusivo del cuadro. Devuelve Hz o abstención, el instante al que se atribuye la estimación, el momento de disponibilidad de muestras y el tiempo de cómputo. La autocorrelación incluye la periodicidad normalizada del pico como puntuación sin calibrar. El baseline carece de puntuación. El momento observado en el dominio de muestras no incluye el cómputo, el búfer del DAW ni latencia añadida por el procesamiento de audio.

El experimento favorece la autocorrelación para el primer prototipo clásico. El control Pitch Tolerance o retune deberá considerar el desplazamiento en el tiempo durante los cambios de nota. El material es limpio, monofónico y sintético. Falta validar ataques y consonantes reales, cambios de vocal, fraseo con aire, registros con múltiples modos de fonación y glides de distinta pendiente. Los tiempos CPU corresponden a Python y NumPy en Linux. El diseño asigna memoria y aún debe portarse y medirse con buffers preasignados en macOS Intel antes de ejecutar en tiempo real.

Usar Python 3.12 con NumPy 2.3.5 y los módulos `f0_compare.py` y `f0_lab.py` del PR #11. Ejecutar `python3 -m unittest -v test_f0_vowel_glides` y `python3 f0_vowel_glides.py > f0_vowel_glide_results.json`. Los cuatro tests pasaron en el entorno registrado en el JSON. Los archivos y resultados del benchmark anterior conservan su versión.
