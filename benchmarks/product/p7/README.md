# P7 · Cierre interno del último grano
Protocolo d0b40876, implementación 35aa1701. En la cola del último grano se completa la suma de ventanas con seco del mismo índice de salida. Se comprobó igualdad con P6 fuera de las colas, identidad para caminos idénticos y suma unitaria. El desfase de fuentes permanece: desplazamiento medio por cola de −2.72 a +2.49 ms en toma 1. La suma unitaria de pesos no garantiza energía constante.

| Medida a intensidad plena | Toma 1, seis segundos | Toma 31 completa |
|---|---:|---:|
| Colas no silenciosas | 14 | 38 |
| Energía p5 respecto a potencias ponderadas (mín. −3 dB) | −3.72 | −3.42 dB |
| Bandas con déficit inferior a −6 dB | 2 | 0 |
| Nuevas muestras >0.001 FS de cambio interno en las colas | 0 | 124 |
| Máximo término interno en zona modificada | 0.000186 | 0.001584 FS |
| Residual no tonal (límite −60 dBFS) | −79.06 | −46.80 dBFS |
| F2 p95 alineado (límite 10%) | 13.45% (142/142) | 59.48% (190/190) |
| Error intensidad media/plena (límite 10 ct) | 6.00/11.06 ct | 8.88/17.54 ct |
| Distancia mediana de envolvente | 0.76 | 0.87 dB |

En 0.982/2.682/3.142 s y la última muestra del extracto, el término interno absoluto P6 → P7 fue 0.005981→0.000052, 0.004028→0.000009, 0.018402→0.000035 y 0.034210→0.000080 FS. A 0.90925 s, coherencia −0.99845 y déficit −7.72 dB en 0–500 Hz frente a la suma de potencias de los componentes: interferencia destructiva. Estas bandas no demuestran un patrón periódico de peine ni permiten descartar coloración en frecuencias más estrechas. Las 124 muestras son cruces instrumentales de umbral, no 124 clics audibles.

**Decisión**: rechazar P7 para promoción. Resuelve el salto de soporte en los eventos medidos, falla energía y no resuelve F2, intensidad ni el residual difícil. No hay valoración humana nueva sobre P7. Conservar A, P6 y sus valoraciones globales históricas. Siguiente unidad propuesta: controlar únicamente el desfase del seco en el cierre, usando continuidad de posición de lectura del último grano hasta volver a retardo cero. Antes de prototipar streaming exigir ganancia sobre P6/P7 sin nuevos saltos ni déficit de energía en estas mismas colas. No implementado en esta unidad.

**Escucha**: P7-Logic.zip contiene original, P6 y P7 nivelados y dos archivos de demostración separados. El motor P2 con máscara A y el lector P7 mueven la fuente sintética de 392.00 a 440.21 Hz medianos (objetivo La4). Esta demostración no puntúa en las puertas. SHA-256 c7fe29481d2c8a61f37c95373332cfe35337fe2369e9e8971b6942b369151358. Los WAV de voz seca y P6 coinciden byte a byte con los anteriores. Atribución, instrucciones y checksums internos en el ZIP.

**Reproducción**: OPENBLAS_NUM_THREADS=1 python benchmarks/product/p6/closure.py VOCADITO_ROOT SALIDA. verification-loop aplicado por el agente: py_compile, controles numéricos, igualdad de WAV previos, revisión y prueba de ZIP, hashes locales/remotos y lectura posterior. Sin hooks, compilaciones ni integración de producto.