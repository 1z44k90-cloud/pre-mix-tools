# P6 · TD-PSOLA contra A en la frase archivada
Prerregistro 5a8a1275. vocadito v3, toma 1, primeros 6 s, 44.1 kHz. Las cinco parejas de comandos coinciden por SHA-256. Retrospectiva de una frase; la medida de residual de A ya cumple aquí. La escucha humana está pendiente.

| Medida | A | TD-PSOLA |
|---|---:|---:|
| Peor mediana / peor p95, órdenes −50/+50/+100 ct | 2.93 / 11.62 ct | 0.95 / 6.14 ct |
| F2 estimado crudo / alineado, p95 | 36.44 / 21.90% | 16.72 / 13.45% |
| Pares F2 en 142 centros estables | 140 | 142 |
| Diferencia mediana de envolvente centrada, plena | 1.67 dB | 0.76 dB |
| Residual no tonal, plena | −66.11 dBFS | −78.06 dBFS |
| Error de intensidad media / plena, 68 cuadros comunes | 5.67 / 10.13 ct | 6.00 / 11.06 ct |
| Movimiento hacia objetivo, media / plena | 7.35 / 13.97 ct | 7.18 / 13.40 ct |
| Cambio de banda alta en ataque / final, mediana | 1.07 / 1.64 dB | 0.54 / 1.33 dB |
| Cambio de flujo espectral en ataque / final, p95 | 0.218 / 0.177 | 0.060 / 0.069 |
| Máxima primera diferencia (también seco) | 0.0750 FS | 0.0750 FS |
| Desvío angular de avance del fundamental, p95 | 0.0691 rad | 0.0681 rad |

Los dos pasan precisión fija, residual y envolvente en esta frase. El nuevo lector reduce varios indicadores, pero ambos superan F2 ≤10% e intensidad plena ≤10 ct. El máximo de muestra y el indicador angular no certifican ausencia de clics, modulación o duplicación percibida. F2 se midió con el ajuste PCM congelado, sin reajustes; el JSON conserva los pares no estimables como null. La comparación alineada usa el centro de lectura ponderado de los dos cabezales o de los granos, con redondeo de una muestra; no elimina la dispersión entre fuentes. El residual y las puertas históricas de amplitud se conservan en el eje de reproducción. El paquete tiene origen común, sin desplazar individualmente interpretaciones; las ganancias de escucha no entran en las métricas.

**Tiempo.** A emplea comandos NACF32 y lecturas de historial: en los centros estables el contenido mediano se leyó 12.63 ms atrás (10.89–18.20 ms); eso no mide latencia integral. La adaptación PSOLA usó 688 máximos observados en el PCM alrededor del siguiente período predicho por NACF. Su búsqueda necesitó hasta 7.53 ms posteriores al máximo; 1154 muestras activas volvieron al seco por falta de soporte. En centros estables la posición ponderada varió de −3.36 a +3.37 ms respecto a la salida. Sin marcas glotales ideales ni anotación usada para generar audio. El código espera la región activa completa para conocer marcas y límites (máximo observado 1650 ms), además de analizar la entrada offline. Un operador streaming necesitaría limitar el horizonte de búsqueda/selección y publicar la latencia; esta implementación no califica para el hilo de audio.

**Procedencia y distribución.** Moulines y Charpentier, *Pitch-synchronous waveform processing techniques*, DOI 10.1016/0167-6393(90)90021-Z, describe la familia; la patente histórica US5973252A, ya registrada en docs/research/F0.md, se usa como antecedente. Ninguna de las dos fuentes otorga permiso de redistribución de una implementación ajena. Se revisó Skatotune b214e6f, skato_shift/src/psola.rs, scheduler por marcas y tratamiento del cruce; su licencia ISC exige conservar aviso, sin importar el plugin Rust ni componentes externos. Para reducir dependencias se adaptó la elección del grano más cercano y el solapamiento lineal de [TD-PSOLA de Sanna Wager](https://github.com/sannawag/TD-PSOLA/tree/faec30e36982862c335df43111456e50a5d91b64). MIT permite uso, modificación y venta con aviso; copia exacta en LICENSE-TD-PSOLA. Solo NumPy/SciPy ya presentes, sin importar ejemplos WAV, librosa, matplotlib ni código de otros plugins. Adaptaciones: espaciado según orden variable, búsqueda de marcas local en ejecuciones tonales y normalización en bordes. Las licencias de código permiten considerar distribución comercial con sus condiciones; la evaluación no es un dictamen de libertad de operación por jurisdicción. Audio vocadito CC BY 4.0 atribuido en el kit.

**Decisión.** Conservar A como referencia y PSOLA como comparador offline. La siguiente unidad mínima es comprobar el candidato congelado en el fragmento difícil de la toma 31 donde A excedía el residual y contrastar la escucha ciega aquí preparada antes de financiar un port streaming. No introducir compensación ni promocionar el prototipo.

**Reproducción.** Extraer Audio/vocadito_1.wav, Annotations/F0/vocadito_1_f0.csv y Annotations/Notes/vocadito_1_notesA1.csv; ejecutar OPENBLAS_NUM_THREADS=1 python benchmarks/product/p6/compare.py /ruta/frames /ruta/vocadito salida. verification-loop aplicado por el agente: py_compile, controles de identidad a cero, hashes de las órdenes, lectura y longitud PCM, pico, integridad del ZIP, revisión del cambio y patrones de secretos. Sin hooks, compilaciones ni ejecución en Logic. ZIP SHA-256 9ffedbc771d891b252379f118effe429bf7abaf939b5eaa5fe6de6e0c4146e0e.