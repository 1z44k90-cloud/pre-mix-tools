# C1 · Control causal de la relación de corrección

Rama experimental lab/correction-control-c1. Prerregistro antes de medir. Recuperar el registro F0.md, decisiones de #4, NACF32 de #15 y controladores comerciales documentados en #4. La patente US5973252A informa sobre periodicidad y seguimiento; Vainonen distingue estimar el periodo de desplazar la forma de onda. Las opciones documentadas de tolerancia/transición de Waves y estabilización de MetaTune motivan comparar políticas de control. No se reproduce su implementación. NACF24 y la línea H1 quedan fuera del ensayo.

**Hipótesis.** Un centro tonal suavizado permite corregir un desvío sostenido preservando más vibrato que el ajuste instantáneo. Puede retrasar la transición entre notas o alterar portamentos. Cromática, A4 = 440 Hz, empates hacia arriba. Dos controladores reciben exactamente los mismos cuadros de NACF32 y deciden únicamente en el instante disponible (final exclusivo). A ajusta al semitono más próximo en cada cuadro. B usa una media exponencial del tono en cents, constante de 80 ms, y corrige el centro al semitono más próximo. Ambos aplican límites ±50 cents. Sin periodo válido: relación 1 y reinicio.

**Banco.** Vocal armónica sintética determinista a 44.1 y 48 kHz con envolvente espectral fija, 0.4 s de silencio inicial, 1 s a A4 +24 cents, 1 s con vibrato ±30 cents a 5 Hz en torno a A4 +12, 1 s de portamento ascendente de A4 a B4, 1 s sostenido B4 −20 y 0.5 s de silencio final. Usar el núcleo C++17 congelado. Render de laboratorio por síntesis armónica con fase acumulada y envolvente de formantes conocida. Acceso a la fase/frecuencia de la fuente reservado al sintetizador y a las etiquetas. Este render sirve para observar el control y no desplaza audio vocal arbitrario.

**Medidas y decisión.** Por tasa y método, usar intervalos interiores (excluir 200 ms al inicio, 100 ms al final): error absoluto medio del primer sostenido ≤2 cents, excursión pico a pico del vibrato entre 80% y 120% de la referencia seca, error RMS de trayectoria durante el glide ≤25 cents, relación unitaria en todo cuadro sin voz, sin valores no finitos. Medir asimismo primer cuadro tonal disponible respecto al ataque, tiempo de asentamiento hasta ±2 cents después del portamento, salto máximo de comando en cents, error de continuidad de fase en el oscilador y desplazamiento de picos espectrales de la vocal sostenida respecto al seco. Estos últimos son descriptivos; medir picos sobre armónicos no equivale a estimar formantes de una voz real. Reportar resultados adversos sin ajustar parámetros. Ninguna aprobación de producción: antes de elegir un desplazador, comparar sobre el mismo audio al menos dos métodos causales y medir latencia entrada/salida, envolvente formántica, transitorios y coste por callback en Intel.
## Resultado C1

Prerregistro f20a1a595e38b3a47b1ac7ae7d56677b9f5a64d3. Núcleo congelado core/nacf.hpp, blob ba88f5e97f91e98fd5a975d07f7ff8f18398d942. Reproducción desde la raíz con compilador C++17 y Python 3 con NumPy:

```sh
c++ -std=c++17 -O2 -Icore benchmarks/correction/c1/frames.cpp -o /tmp/premix-c1-frames
python3 benchmarks/correction/c1/compare.py /tmp/premix-c1-frames
```

Los resultados numéricos de ambas tasas se conservan en benchmarks/correction/c1/results.json. Rangos entre 44.1 y 48 kHz, con redondeo:

| Control | Error sostenido (cents) | Excursión de vibrato respecto al seco | RMS del glide (cents) | Asentamiento B4 |
|---|---:|---:|---:|---:|
| Instantáneo | 0.013–0.017 | 78.6–78.7% | 32.36 | 32 ms |
| Centro 80 ms | 0.012–0.016 | 115.8% | 32.16 | 72 ms |

**Decisión: ambos fallan el conjunto de puertas.** El centro de 80 ms logra la banda de vibrato, con sobreexcursión y 40 ms adicionales de asentamiento. Ambos exceden los 25 cents RMS en el portamento y muestran saltos de comando próximos a 98 cents en la secuencia. Se mantiene el instantáneo como comparador de laboratorio. No se promueve ningún método al producto.

El primer cuadro tonal estuvo disponible unos 12 ms tras el ataque precedido de silencio; el analizador ya tenía historial. Esta cifra depende de la alineación del salto. La trayectoria realizada se calcula a partir de fuente y comando, y se aplica al oscilador de prueba. El oscilador conserva la fase acumulada, con discrepancia numérica de incremento inferior a 1.2e-12 rad. El render conserva por construcción las frecuencias centrales del filtro sintético; los picos armónicos medidos en las dos bandas se movieron −12.5 y −30 Hz. Quedan sin medir la conservación del timbre de voz grabada, la percepción de artefactos, el coste del hilo de audio y la latencia de un desplazador. La condición sin periodo comprende los cuadros sin voz observados en este estímulo con silencio. Consonantes y ruido requieren controles propios.

**Siguiente unidad:** prerregistrar una comparación en datos reservados entre estos controles fijos y una política de reducción de corrección durante deslizamientos sostenidos. Incluir cambios discretos reales y ruido para detectar falsos deslizamientos. Mantener comparadores y umbrales de C1. Posteriormente comparar desplazadores causales sobre la misma voz, con medidas de retardo, transitorios, fase y envolvente espectral antes de cualquier integración.
