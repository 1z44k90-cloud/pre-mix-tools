# Validación de PITCH con voz real · Issue #18

Usar el mismo fragmento autorizado de 15–30 s y el mismo artefacto en los dos hosts. Basta un fragmento con una vocal sostenida, una transición cantada, consonantes y una pausa de silencio digital. Mantener privada la grabación. Registrar el SHA del build, checksum del paquete, macOS, modelo Intel, versión del host, frecuencia, buffer y canales de la pista. La aprobación previa de #8 corresponde a la versión de paso directo.

1. Instalar los bundles del paquete según su README. En FL Studio insertar PITCH VST3 en el mezclador. En Logic Pro insertar el efecto AU PITCH en una pista de audio. Desactivar los demás efectos, el dither y la normalización para la comparación. Mantener ganancia unitaria y reproducción a velocidad normal.
2. Antes de la voz, reproducir un tono de 440 Hz, seguido de silencio digital. Tras la adquisición deben observarse aproximadamente 440 Hz, A4/La4, desviación próxima a 0 cents y periodicidad alta. Un tono ligeramente más agudo debe dar cents positivos y uno ligeramente más grave, negativos. Anotar los valores visibles y si desaparecen al entrar al silencio. La periodicidad es un indicador del carácter periódico de la señal.
3. Reproducir la voz y abrir el editor. Comprobar que la frecuencia y la nota siguen la vocal y la transición, que la desviación cambia con la afinación, y que al llegar al silencio sostenido aparece el estado no tonal sin conservar una nota anterior. Las consonantes pueden contener componentes periódicos. Registrar el tiempo del clip si una indicación parece errática. La voz sin anotación sirve para evaluar usabilidad y continuidad.
4. Cerrar y reabrir el editor con transporte activo y luego volver a iniciar la reproducción desde el silencio. Registrar valores congelados, saltos de audio, clics o problemas de apertura. Guardar captura si falla.
5. Exportar el mismo tramo con el efecto activo y omitido, sin mover el origen. Comparar las pistas alineadas muestra a muestra, con una de ellas en polaridad invertida, al mismo nivel. Registrar pico residual y unidad. Si hay diferencia, anotar modo de exportación y formato antes de atribuirla al plugin.

En #18 registrar una fila por host:

| Host / versión / formato | Build y configuración | Tono y signo | Silencio y reapertura | Voz | Pico residual | Resultado |
|---|---|---|---|---|---|---|
| FL Studio / VST3 | | | | | | pendiente |
| Logic Pro / AUv2 | | | | | | pendiente |

Aprobar por host cuando se observe seguimiento, limpieza de la lectura en silencio y paso directo con cancelación en el render controlado. Conservar como pendiente cualquier punto sin observación. Ante un fallo conservar el mensaje, el tramo y la configuración reproducibles. Registrar la evidencia en #18 antes del siguiente hito.
