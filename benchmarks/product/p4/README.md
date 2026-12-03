# P4 · Diagnóstico acústico del bypass

Prerregistro 22837335. Toma 31 de desarrollo y 25 de evaluación, sin ajuste entre tomas. Controlador y NACF originales. Las tres variantes reciben las mismas órdenes. El lector alineado centra el barrido alrededor de un retardo seco fijo D de 1764 muestras. Cada lectura, incluida interpolación, está disponible al emitir n+D. Se descuenta D para medir y escuchar. Es alineación del centro del barrido, no coincidencia de fase instantánea con una señal transpuesta. Hacia los extremos se emplea relleno con ceros. Es un experimento offline.

| Toma | Residual P2 | Alineación sola | Alineación + cruce de 10 ms | p5 energía de mezcla vs potencia ponderada |
|---|---:|---:|---:|---:|
| 31 | −42.01 dBFS | −41.23 | −39.87 | −3.98 dB |
| 25 | −51.86 dBFS | −51.45 | −51.41 | −3.25 dB |

En P2 todo el residual se produce con el camino procesado activo. En núcleos anotados como no tonales, NACF habilitó el procesamiento durante 277 ms y 450 ms respectivamente. El 70.15% y 99.03% de la energía residual original queda a más de 20 ms del interruptor más cercano. Esto localiza un desacuerdo sostenido entre máscara causal y anotación; no demuestra que la anotación describa perfectamente la voz. El shifter convierte esa decisión en una diferencia de muestras. Con el lector alineado a relación unitaria desde reset, la diferencia máxima es cero. Forzar seco con anotaciones también anula el residual por construcción y solo sirve de control. Alinear sin cambiar la máscara no resuelve el fallo.

El cruce reduce la contribución máxima del cambio de ganancia de 0.4353 a 0.00171 FS en 31 y de 0.1765 a 0.00048 en 25. El mayor salto de muestra cae de 0.640 a 0.167 y de 0.150 a 0.042 FS. Sin embargo, el cruce prolonga la contribución húmeda tras desactivación: 35.47% y 1.30% de la energía residual cae con la puerta apagada. En ambas tomas el déficit p5 excede el límite de 3 dB durante el cruce, evidencia de interferencia destructiva. No hay calificación de continuidad de fase ni escucha humana registrada.

Los mandos −50/+50/+100 ct cumplen los límites P3 en ambas tomas (peor mediana 0.92, peor p95 4.67 ct con cruce). Intensidad completa sigue fuera de ±10 ct de error mediano: 15.62 y 17.60 ct. El p95 de desplazamiento estimado de F2 es 3.59% y 61.11%, con 188 y 270 pares; estimación LPC sin verificación independiente. F2 sigue abierto. Resultados por toma y cobertura en results.json y fixed.json.

**Decisión**. Rechazar el cruce evaluado para promoción. Las dos tomas están consumidas. Siguiente decisión de Product Lab: prerregistrar una prueba aislada de habilitación causal del camino húmedo frente al control congelado, cuantificando tanto el residual como la corrección tonal omitida en otra toma. Antes de adoptar un nuevo cruce también deberá resolverse el déficit de energía. Sin cambios al detector ni al producto.

**Reproducción**. Usar el adaptador frames C4 y el encabezado NACF congelado como en PRODUCT_P2.md. Descomprimir los WAV y los CSV de F0 de vocadito 31 y 25 en un directorio. Con NumPy y SciPy ejecutar ambos comandos desde este directorio:

    OPENBLAS_NUM_THREADS=1 python bypass.py /ruta/frames /ruta/vocadito /ruta/salida
    OPENBLAS_NUM_THREADS=1 python fixed.py /ruta/frames /ruta/vocadito /ruta/salida

Kit de escucha: tres WAV a la misma ganancia, muestra inicial 66270 de la toma 25, intervalo elegido por máxima diferencia original en el núcleo no tonal. Los nombres indican los tratamientos; no es una prueba perceptual ciega. SHA-256 del ZIP: 8d4fd17c52c4f43ce3f3843fc5986d711defbeee573299550e1bdb6bc25360f5. Atribución vocadito v3, autores y licencia CC BY 4.0 incluidos.
