# Instrumento de formantes · evaluación reservada
Protocolo 27e0469e, implementación congelada 5828c9f0 antes de medir. Cuatro frases, dos estados cada una, 44.1 kHz. Ninguna frecuencia objetivo ni BW del generador entra a estimate(segment). Punto de inicio y límites comunes; selección por error de ajuste. Armónicos medidos en PCM con F0 YIN. La excitación varía en registro, fase, pendiente y ondulación. El modelo de medición omite la tercera resonancia del generador.

| Peor p95 por estado | F1 ajuste | F2 ajuste | F2 LPC ordinal |
|---|---:|---:|---:|
| Seco |9.12%|2.21%|62.08%|
| Excitación +100 ct, resonancias constantes |7.47%|3.61%|61.10%|
| Resonancias +300 ct |6.00%|2.09%|2.65%|

El ajuste pasa 8/8 estados incluyendo el cambio positivo; hay 96/96 cuadros válidos en cada control. LPC pasa 5/8 estados. En 12/96 cuadros secos otro polo estaba más cerca del F2 ajustado a partir de PCM que el segundo por orden. Es un indicador de ambigüedad, no una reasignación de etiquetas. Las ventanas solapadas dentro del mismo estado no son observaciones independientes.

Un retardo puro de 604 muestras alteró el F2 aparente en la transición hasta un 43.59% (24/36 pares estimables en conjunto; solo 2/9 en la frase de 115 Hz). Compensarlo recuperó el PCM exacto. Para el lector con período conocido, las medianas de cambio F2 por estado fueron −6.06 a −5.23% para −100 ct y +5.70 a +6.33% para +100 ct, cerca de las predicciones proporcionales −5.61% y +5.95%. Esto distingue transporte de la envolvente de un formante fijo. El éxito del instrumento en núcleos estables no se extiende a fronteras, voz natural ni al plugin.

**Decisión**: retener el ajuste ciego como instrumento para contrastar cuadros vocales estables, con evaluación de cobertura. Mantener A, el umbral histórico de F2 y los bloqueos de residual e intensidad. Siguiente unidad: contrastar ambos estimadores en los eventos de voz ya archivados, separar transiciones y cuadros estables, alinear el tiempo de lectura y registrar desacuerdo o ausencia de estimación antes de atribuir cambios al shifter. Sin compensación ni promoción de producto.

**Verificación**: procedimiento verification-loop aplicado por el agente principal usando el registro recuperado. Sintaxis py_compile, inspección del código y las entradas del estimador, revisión de espacios y patrones de secretos, ejecución numérica única y recálculo separado de puertas sobre el JSON. El resumen inicial de fronteras no manejaba valores ausentes; se corrigió el resumen para contar únicamente pares finitos sin cambiar el ensayo ni reejecutarlo. Sin hooks ni /verify autónomo. Reproducción: OPENBLAS_NUM_THREADS=1 python benchmarks/product/formants/heldout.py salida.json.