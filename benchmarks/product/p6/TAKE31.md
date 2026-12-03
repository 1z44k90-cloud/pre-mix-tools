# Cierre retrospectivo · toma 31
Mediciones recuperadas del registro de salida de la ejecución de 34a9ed61. El JSON transitorio completo no sobrevivió al cambio de entorno; se conservan los valores verificables ya emitidos sin repetir el ensayo. La comparación empleó las mismas cinco órdenes y la máscara histórica completa (135080 muestras). No es generalización independiente.

| Indicador | A | TD-PSOLA |
|---|---:|---:|
| Residual completo, plena | −42.0118734657 dBFS | −46.6991810327 dBFS |
| Segundo más energético de A, inicio muestra 19933; 15484 muestras no tonales | −34.3224 dBFS | −43.6805 dBFS |
| Peor p95 de afinación fija | 13.646 ct | 7.596 ct |
| F2 alineado p95 | 66.176% (187/190) | 59.482% (190/190) |
| Distancia de envolvente | 1.452 dB | 0.874 dB |
| Error intensidad media/plena, 104 cuadros | 10.265/18.281 ct | 8.880/17.542 ct |
| Omisión por retorno al seco, orden ≥8 ct | 0/227512 | 455/227512 muestras (10.317 ms, 0.200%) |
| Movimiento ≤2 ct hacia destino, intensidad plena | 31/104 | 34/104 |
| Pico de salto de muestra, seco 0.16693 FS | 0.63997 FS | 0.18277 FS |
| Cambio de energía aguda en ataque/final | 0.868/1.714 dB | 0.227/0.511 dB |

PSOLA mejora el residual 4.69 dB pero queda 13.30 dB por encima del límite de −60. Tampoco supera F2 ni intensidad plena. A permanece referencia, PSOLA comparador offline. No se justifica portarlo a streaming en esta unidad.

**Escucha, evidencia del propietario distinta del ensayo 31.** P6-Logic.zip, frase de toma 1, Logic Pro 44.1 kHz. Calificaciones globales corregidas: A 2/5, TD-PSOLA 4/5, original 5/5. Inteligibilidad y claridad favorables. Clics audibles ensucian las señales procesadas. Sin puntos temporales del oyente ni puntuaciones separadas por dimensión. Puerta acústica abierta. Próxima unidad: localizar saltos internos en los mismos WAV mediante controles causales y trazas; evitar filtros de salida.