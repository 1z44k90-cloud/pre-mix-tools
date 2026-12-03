# P5 · Decisión acústica
Toma 1 completa de vocadito v3, 44100 Hz, independiente por grabación. Prerregistro 91b20303efb68c512676f12aaebe865b489fe69c. P2 congelado reconstruido con igualdad exacta de muestras en ambas intensidades. Fuente: Rachel Bittner, Katherine Pasalo, Juan José Bosch, Gabriel Meseguer Brocal y David Rubinstein, [vocadito v3](https://doi.org/10.5281/zenodo.5578807), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ZIP MD5 dea40fd18f14d899643c4ba221b33a46. Hashes de PCM en WAV y del CSV en results.json.

| Método | Residual dBFS | Orden tonal omitida por bypass (ms / %) |
|---|---:|---:|
| A · P2 | −70.85 | 0 / 0 |
| B · periodicidad ≥0.85 | −73.76 | 247 / 1.79 |
| C · dos cuadros para activar | −75.00 | 532 / 3.86 |
| D · cuadro adicional con última orden | −73.94 | 502 / 3.64 |
| E · cuadro adicional a unidad | −73.98 | 502 / 3.64 |

369600 muestras en núcleos no tonales y 13.787 s de órdenes P2 elegibles en regiones anotadas como tonales. La selección más estricta reduce el residual 2.91 dB. Exigir persistencia aporta otros 1.23 dB y omite otros 285 ms. La retención de un cuadro recupera 30 ms de habilitación. Bajo idéntica puerta y span D/E, mantener la última relación cambia el residual menos de 0.04 dB en esta toma. Esa diferencia incluye la historia de fase del lector. Omitido significa que el bypass impidió una orden P2 de al menos 8 ct; la fracción no cuantifica intención musical ni garantiza afinación efectiva en cada muestra. El control seco anula el residual por construcción. El lector P2 a relación unitaria con span variable y puerta C aún produce −74.85 dBFS respecto al seco; el retardo del lector también contribuye. Estas energías no son aditivas.

**Decisión.** C cumple el límite conjunto exploratorio de residual y omisión en esta toma. P2 ya cumple el límite de residual. Sin evidencia aquí de que C rescate una toma que P2 reprueba. B ofrece menos omisión que C; las cinco variantes quedan en laboratorio. Sobre 440 cuadros comunes, C sigue el objetivo a mitad y plena intensidad con errores medianos de 5.59 y 9.22 ct y movimiento ordenado. El p95 de F2 estimado por LPC es 59.28% (769 pares), superior al 10%. Se mantienen las puertas acústicas históricas, incluyendo intensidad entre tomas y escucha. No extrapolar a seguridad en tiempo real.

**Próxima unidad**: aplicar A/B/C congelados únicamente como diagnóstico retrospectivo sobre las tomas difíciles ya consumidas usando las mediciones P3/P4 como referencia. Medir si la habilitación reduce sus excesos de residual y a qué coste tonal, antes de consumir más voces o ajustar parámetros. Reservar evaluación prospectiva distinta para cualquier cambio. La toma 1 queda consumida.

**Reproducción**: adaptador C4 frames.cpp de lab/correction-control-c1 con core/nacf.hpp congelado como en P2. Extraer Audio/vocadito_1.wav y Annotations/F0/vocadito_1_f0.csv. Ejecutar `OPENBLAS_NUM_THREADS=1 python benchmarks/product/p5/trial.py /ruta/frames /ruta/vocadito results.json`. NumPy 2.3.5 y SciPy 1.17.0.