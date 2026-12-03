# P2 · Primer recorrido completo de Product Lab en PCM

Unidad offline, sin plugin nuevo. Recuperar el núcleo de core/nacf.hpp y el lector de la revisión P1. El controlador selecciona nota permitida en una máscara de doce clases, cromática por defecto o máscara de escala con tónica. Histéresis en cents para cambios de objetivo, tolerancia para mantener una nota, intensidad 0–1 y constante temporal de corrección. Sin F0 válida se solicita unidad. Desplazador B usa cuatro períodos del último cuadro disponible; arranque con historial neutro, sin F0 de etiqueta. Para este ensayo la voz es monofónica. Los resultados de adquisición y transitorios se mantendrán separados de las ventanas interiores.

Prerregistro previo a medición. A 44100 y 48000 Hz, vocal armónica estacionaria con 0.15 s de silencio inicial y final, una nota por clip de 2 s. Casos: A3 +32 cents en cromática (−32); la misma con intensidad 0.5 (−16); A3 +5 con tolerancia 8 (unidad); A#3 +12 en escala de Do mayor con tónica Do (B3, +88); intensidad cero (paso directo). Velocidad 25 ms e histéresis 6 ct. Objetivos referidos a A4=440. Puertas: frecuencia de salida en tramo central dentro de 5 cents del objetivo esperado, variación RMS a ventanas de 50 ms ≤3 dB, tamaño idéntico y valores finitos. Bit-identidad de bypass al seleccionar intensidad cero. Registrar primera disponibilidad del detector respecto al ataque y pico de diferencia al arranque como descriptivos. Preasignación, persistencia entre bloques y timbre/formantes de voces reales se validan aparte; no usar el resultado para distribuir el plugin.
## Resultado

Cinco de cinco casos a cada tasa (10/10). Peor |error| central 0.00574 cents, variación RMS ≤0.320 dB. Intensidad cero y tolerancia dieron identidad en estos clips. El primer cuadro válido llegó ≈12 ms después de estos ataques precedidos de silencio. La diferencia instantánea máxima activo−seco en los primeros 100 ms alcanzó 0.997 FS: incluye desfase y cambio de frecuencia; no es una medición de clic ni aprobación de los ataques. Este render de archivo usa memoria proporcional a la duración. No instalarlo en el hilo de audio.

La misma rutina de lectura de P1 recibe ahora el período estimado disponible y una orden temporal. Se verificó que la extracción de esa rutina común conserva ambos JSON exactamente. Se comprobó además la entrada/salida WAV de la CLI. Mantener alineación Dry/Wet, cambios de período, preservación de formantes y latencia como puertas abiertas.

Desde la raíz, con Python/NumPy y compilador C++17 en el entorno de desarrollo:
```sh
git show 631519863c4c00cadb8525743c5e0842a08daa67:benchmarks/correction/c4/frames.cpp > /tmp/premix-frames.cpp
c++ -std=c++17 -O2 -Icore /tmp/premix-frames.cpp -o /tmp/premix-frames
python3 benchmarks/product/p2/p2_test.py /tmp/premix-frames salida
python3 benchmarks/product/p2/correct.py /tmp/premix-frames voz.wav voz-corregida.wav --mask 0,2,4,5,7,9,11 --root 0 --speed 25 --amount 1 --tolerance 8 --hysteresis 6
```
La CLI acepta WAV PCM16 mono a 44.1/48 kHz. Solicita un archivo de salida distinto. Para escuchar los renders ya preparados en Logic basta importar cada par IN/OUT al mismo origen. El propietario no necesita instalar herramientas de desarrollo.