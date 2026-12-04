# P8 · Continuidad del reloj de lectura
Prerregistro c113a5dd, implementación 77588e4d. Se reutiliza el principio de Skatotune de separar tiempo de contenido y tiempo de salida y la geometría TD-PSOLA P6. Única variable: posición fraccionaria de lectura del seco. Los centros, pesos, selección de marcas, órdenes y soporte de los últimos granos proceden de P7. Se alinea el seco con el último grano al activar su contribución y se reduce su offset a cero con smoothstep del peso existente. Sin retardo residual al finalizar ninguna cola ni al final de archivo. La posición de un cabezal inactivo es convencional: las velocidades extremas en results.json incluyen su inicialización. detail.json separa intervalos consecutivos con ambos caminos activos.

| Plena intensidad | Toma 1, 6 s | Toma 31 |
|---|---:|---:|
| Energía p5 P7 → P8 (mínimo −3 dB) | −3.72 → −1.05 dB | −3.42 → −2.06 dB |
| Peor déficit en bandas amplias | −0.86 dB | −1.93 dB |
| Muestras nuevas sobre 0.001 FS frente a P6 (P7 → P8) | 0 → 0 | 124 → 356 |
| Máximo término interno en la región modificada | 0.000894 FS | 0.007365 FS |
| Residual no tonal, límite −60 | −78.49 dBFS | −46.75 dBFS |
| F2 p95 alineado, límite 10% | 13.45% (142/142) | 59.48% (190/190) |
| Error intensidad media / plena, límite 10 ct | 6.00 / 11.06 ct | 8.88 / 17.54 ct |
| Error tonal fijo: peor mediana / peor p95 | 0.95 / 6.14 ct | 1.05 / 7.66 ct |
| Envolvente mediana | 0.76 dB | 0.87 dB |

**Causa y controles.** Los cuatro eventos conocidos quedan bajo 0.00008 FS. Mantener como control la cabeza seca en el mismo índice de fuente que el grano durante la mezcla da 0 dB de déficit (señales coincidentes); ese control por sí solo no retorna al tiempo original. En P8 el retorno sí recupera el índice absoluto, pero varía la velocidad con peso seco no nulo. En 9/27 muestras por toma la posición deja de avanzar o retrocede aun restringiendo la medición a dos muestras consecutivas en mezcla. A 10.489365 s, toma 31, del término interno −0.007365 FS corresponden −0.007174 al movimiento del seco, −0.000191 a pesos, cero al lector húmedo. Las 356 muestras superan el límite local previamente satisfecho por P6; no representan 356 clics percibidos.

**Fase, modulación y límites.** Ninguna banda amplia cruza −6 dB, pero un análisis suplementario de bins nativos con ventana Hann y energía relativa >−40 dB encuentra déficits locales >6 dB en 8/13 y 27/38 colas analizables. Mínimos −18.35 dB (13.11 kHz) y −34.66 dB (4.69 kHz). Indican interferencia selectiva, sin demostrar por sí solos un peine estacionario ni su audibilidad. El p95 del cambio de F0 P8/P7 en ventanas que tocan colas fue 0.50/0.41 ct: solo 10/74 y 45/212 pares estimables. No acredita ausencia de modulación. La pantalla de órdenes fijas conserva las puertas históricas pero no sustituye ese diagnóstico local.

**Decisión.** Rechazar esta trayectoria para promoción. Mantener A y P6, diferir streaming. No ampliar ventanas por tanteo. Siguiente unidad propuesta: antes de otro render, usar offsets y duración de cada cola para evaluar si un retorno monotónico a tiempo cero es físicamente viable con un límite de velocidad compatible con el presupuesto de afinación. Cuando no lo sea, evaluar una decisión anterior de planificación de la marca final en vez de forzar la recuperación en la cola. Ningún cambio de detector o producto.

**Reproducción.** OPENBLAS_NUM_THREADS=1 python benchmarks/product/p6/return_path.py VOCADITO_ROOT results.json y del mismo modo return_detail.py VOCADITO_ROOT detail.json. verification-loop aplicado: sintaxis, igualdad fuera de soporte, referencia independiente de mezcla, cobertura, comprobación de deriva, descomposición del pico y revisión del cambio. Sin recompilar ni solicitar otra escucha.