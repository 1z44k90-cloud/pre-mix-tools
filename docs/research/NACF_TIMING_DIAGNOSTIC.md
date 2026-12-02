# Diagnóstico temporal de NACF

La evidencia del propietario está en [Issue 15](https://github.com/1z44k90-cloud/pre-mix-tools/issues/15#issuecomment-7334665711). La revisión compilada fue f3f425fe8f66819d800c29cba663e32676293632, MacBook Intel i7-4960HQ, Ventura 13.6.4. Las 12 configuraciones cumplieron p99 ≤25%; cuatro incumplieron la puerta de cero incidencias. Los 40 execution overruns y 316 absolute misses pueden corresponder a eventos solapados.

## Auditoría

El benchmark original mide reloj monotónico antes y después de processBlock. Ese intervalo incluye cualquier desalojo del hilo o interrupción que ocurra entre ambas lecturas. El contador absolute misses compara la finalización con un calendario absoluto construido al inicio. sleep_until puede retornar tarde, y después de una pausa grande el programa intenta recuperar los plazos anteriores. Por ello varios bloques consecutivos pueden fallar por una sola pausa. En 48000/64/32 existió un absolute miss con cero execution overruns. Los datos disponibles permiten estas distinciones, pero todavía no permiten atribuir causalidad a batería, detector o sistema operativo.

## Unidad de diagnóstico

La modalidad --diagnose selecciona una sola configuración y conserva datos por bloque. Usa CLOCK_THREAD_CPUTIME_ID para observar tiempo consumido por el hilo junto al intervalo monotónico de procesamiento. Registra retraso respecto a la liberación prevista, instante de salida y plazo absoluto. La diferencia entre pared y CPU orienta la investigación, con límites por sobrecarga y resolución de las lecturas. Un tiempo CPU alto también puede depender de frecuencia, caché o contención. Ninguna de esas medidas por sí sola demuestra una causa concreta.

El almacenamiento se reserva antes del bucle. CSV e informe se escriben después de medir. Las lecturas CPU añaden coste al diagnóstico y deben constar en su interpretación. Las puertas siguen usando tiempo de pared, p99 ≤25% del plazo y cero execution overruns y absolute misses. Una duración menor de 600 segundos solo explora el comportamiento. Los ocho resultados previos sin incidencias conservan su trazabilidad.

## Repetición del propietario

Extraer el paquete nacf-ventura-intel y abrir Terminal en la carpeta que contiene nacf-diagnose.sh. Conectar el cargador, confirmar corriente y mantener el Mac abierto. Terminar tareas intensivas voluntarias y anotar cualquier actividad concurrente. Ejecutar una orden cada vez, con diez minutos por orden.

~~~sh
bash nacf-diagnose.sh 1
bash nacf-diagnose.sh 2
bash nacf-diagnose.sh 3
bash nacf-diagnose.sh 4
~~~

| Opción | Hz | Bloque | Ventana |
|---|---:|---:|---:|
| 1 | 44100 | 64 | 32 ms |
| 2 | 48000 | 64 | 32 ms |
| 3 | 48000 | 64 | 24 ms |
| 4 | 48000 | 128 | 24 ms |

El script verifica checksums, versión de sistema y corriente inicial. Captura CPU, revisión, alimentación inicial y final, salida y estado. Adjuntar cada archivo diagnostico-*.tar.gz al Issue 15. Si aparece un bloqueo del sistema al ejecutar, conservar el mensaje exacto y la configuración de seguridad. El paquete usa utilidades incluidas en macOS. Las pruebas restantes pueden completarse en sesiones separadas.

## Decisión posterior y Core Audio

Revisar el CSV por incidente y por rachas antes de proponer una optimización. Una repetición con CPU del hilo excesiva dentro de processBlock justificaría investigar el coste del detector conservando paridad. Un patrón de retrasos de despertar con CPU baja justificaría la siguiente unidad con callbacks reales de Core Audio.

Ese arnés deberá usar AudioDeviceIOProc, registrar dispositivo, tasa y tamaño realmente negociados, timestamps de entrada/salida, tiempo monotónico al entrar y salir y datos preasignados. El intervalo entre callbacks y el plazo de presentación deben analizarse con la semántica del dispositivo. Mantener la evidencia sleep_until, la instrumentación CPU y la nueva prueba HAL identificadas por modalidad y revisión. Las puertas existentes siguen vigentes hasta una decisión científica explícita. Issue 18 sigue condicionado a Issue 15.

Apple documenta que inNow de AudioDeviceIOProc incluye latencia de planificación al despertar el hilo, y que inInputTime/inOutputTime corresponden al primer frame adquirido/presentado. Esta distinción fundamenta el siguiente arnés. [Documentación Apple](https://developer.apple.com/documentation/coreaudio/audiodeviceioproc)
