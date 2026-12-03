# P3 · Lector B en streaming C++17

Prerregistro [PRODUCT_P3.md](PRODUCT_P3.md). Núcleo experimental mono en [stream.hpp](../../benchmarks/product/p3/stream.hpp). Se reutilizó NACF32 sin cambios. Cada salida consume el comando disponible antes de leer su muestra; un cuadro terminado en la posición exclusiva `end` afecta por primera vez a la muestra de índice `end`. Se mantienen la fase del lector, el estado de corrección y 4096 muestras en un buffer circular. Una máscara cambiada invalida la nota retenida cuando ya no está autorizada. Reset reinicia todos los relojes y conserva los parámetros.

**Paridad aprobada en las señales ensayadas.** Dos tasas (44.1/48 kHz), dos segundos por caso, intensidad 0/0.5/1 cromática y escala mayor, bloques 64/128/256 y secuencia variable 17/256/33/128/64. Las 32 comparaciones con el render P2 dieron error máximo de 1.56e-11 FS (puerta 1e-6). Intensidad cero dio identidad bit a bit. Reset a mitad de dos entradas iguales reprodujo la primera mitad exactamente. La secuencia de eventos de bypass y cambio simultáneo de máscara, velocidad e intensidad produjo salidas finitas e idénticas para todas las particiones. Los controles de tono se aplican al próximo cuadro disponible. Bypass opera en la muestra pedida y mantiene el análisis y la fase activos.

**Bordes de bypass abiertos.** Al entrar/salir de bypass sobre la vocal sintética, los saltos de primera diferencia fueron 0.511/0.634 FS a 44.1 kHz y 0.513/0.636 FS a 48 kHz. Los correspondientes saltos secos fueron ≤0.016 FS. El tramo en bypass fue idéntico al seco. La futura transición necesita alineación, suavizado y medición de nuevo en el empalme. En el salto de parámetros posterior, el máximo de la primera diferencia durante el siguiente hop y dos muestras fue 0.0183/0.0168 FS a 44.1/48 kHz. Esta prueba usa una única transición y fase por tasa.

**PDC abierto.** Impulso unitario en tres posiciones, lector aislado con período 1/220 s, órdenes −50/0/+50/+100 cents. Modo seco/unidad: primer y último arribo en 0 muestras. Para las órdenes activas, el primer arribo detectable (>1e-9 FS) varió de 74 a 332 muestras a 44.1 kHz y de 108 a 398 a 48 kHz. El máximo y el último arribo dependen de la fase y del comando; ver todas las filas en [stream_results.json](../../benchmarks/product/p3/stream_results.json). No se ha fijado retardo para reporte al host. Un impulso enviado a la cadena de detección sin contexto periódico solo probaría su ruta seca.

**Memoria y tiempo.** El estado ocupa 178600 bytes en este ABI de 64 bits. La ruta de procesamiento usa arrays de tamaño fijo, sin locks. El arnés observó cero llamadas a new ordinario durante los bloques. Medición exploratoria Linux x86_64, AMD EPYC 9V74, GCC 14.2.0 -O2, señal con silencio y tono, una corrida por configuración. P99 con bloques fijos entre 121 y 360 µs. Estos datos cubren el detector y el lector juntos; la aprobación Intel Ventura, CoreAudio y el presupuesto por callback siguen pendientes. No se hizo una prueba física. Mantener el prototipo aislado hasta cerrar bypass, PDC, coste Intel y las puertas de audio real.

## Reproducir

Desde la raíz del repositorio, con NumPy y un compilador C++17 disponibles:
```sh
git show 631519863c4c00cadb8525743c5e0842a08daa67:benchmarks/correction/c4/frames.cpp > /tmp/p3-frames.cpp
c++ -std=c++17 -O2 -Icore /tmp/p3-frames.cpp -o /tmp/p3-frames
c++ -std=c++17 -O2 benchmarks/product/p3/stream_test.cpp -o /tmp/p3-stream
c++ -std=c++17 -O2 benchmarks/product/p3/stream_impulse.cpp -o /tmp/p3-impulse
python3 benchmarks/product/p3/stream_verify.py /tmp/p3-frames /tmp/p3-stream /tmp/p3-impulse > /tmp/p3-stream-results.json
```
