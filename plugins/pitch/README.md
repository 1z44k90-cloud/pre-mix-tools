# PITCH 0.1.0

Prototipo interno para validar la integración VST3 y AUv2 en macOS Intel. Acepta canales de entrada y salida mono o estéreo. Copia la señal sin alterar muestras ni agregar latencia. La corrección de afinación, la interfaz visual y el sidechain se incorporarán en builds posteriores.

## Compilación reproducible

En un entorno macOS con Xcode Command Line Tools, CMake 3.25 y Ninja, desde la raíz del proyecto:

```bash
deps="$(mktemp -d)"
bash plugins/pitch/fetch-dependencies.sh "$deps"
cmake -S plugins/pitch -B build-pitch -G Ninja \
    -DIPLUG2_DIR="$deps/iPlug2" \
    -DCMAKE_OSX_ARCHITECTURES=x86_64 -DCMAKE_OSX_DEPLOYMENT_TARGET=13.0 \
    -DCMAKE_BUILD_TYPE=Release
cmake --build build-pitch
ctest --test-dir build-pitch --output-on-failure --no-tests=error
```

Los bundles de esa compilación quedan en `build-pitch/out`. El workflow oficial registra validación del núcleo, arquitectura, versión mínima de macOS, firma ad hoc, Steinberg VST3 Validator y Apple `auval`. La firma ad hoc y los validadores no certifican Gatekeeper, Ventura en ejecución ni los hosts de usuario. La distribución pública requiere una revisión de firmas, licencias transitivas y marcas.

## Prueba en DAW

Descomprime el archivo `.tar.gz` de CI y copia `PITCH.vst3` a `~/Library/Audio/Plug-Ins/VST3` para FL Studio o Ableton Live 12. Copia `PITCH.component` a `~/Library/Audio/Plug-Ins/Components` para Logic Pro. Reinicia el host o reescanea su lista de plugins.

Carga PITCH en una pista mono y después en una estéreo. Reproduce un archivo conocido, exporta con y sin PITCH y verifica que ambos renders se cancelen al invertir la polaridad de uno. Registra versión exacta de DAW, macOS, arquitectura, formato, commit del build y resultados. Si macOS bloquea el bundle, registra el mensaje. Mantén activadas las protecciones del sistema.

Los identificadores AUv2 son `aufx / Ptch / Pmxt`. El VST3 usa el UID que iPlug2 deriva del código de fabricante `Pmxt` y el código de producto `Ptch`. Conserva los identificadores al evolucionar el plugin.
