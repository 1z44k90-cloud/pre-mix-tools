# PITCH 0.2.0 · Monitor tonal

PITCH monitoriza voces monofónicas y entrega la señal original, muestra por muestra. NACF32 analiza el canal mono o el izquierdo de una pista estéreo a 44.1 o 48 kHz. La interfaz indica estado tonal, frecuencia fundamental, nota más cercana a La4 = 440 Hz, desviación en cents y periodicidad como indicador de confianza. Fuera de esas frecuencias de muestreo se conserva el paso directo y se indica que el análisis no está disponible.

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

Cierra el DAW. Descarga el artefacto **PITCH-macOS-x86_64** de la ejecución de GitHub Actions del monitor y descomprime el ZIP. Abre Terminal en la carpeta que contiene el archivo tar.gz y su checksum y ejecuta:

```bash
shasum -a 256 -c PITCH-macOS-x86_64.sha256
```

Continúa únicamente si ves `PITCH-macOS-x86_64.tar.gz: OK`. Descomprime el tar.gz con Utilidad de Compresión. Guarda una copia del PITCH anterior si ya estaba instalado. En Finder usa **Ir → Ir a la carpeta** y copia los bundles a estas ubicaciones de tu cuenta, creando las carpetas de destino si hacen falta:

| Host | Bundle | Carpeta |
| --- | --- | --- |
| FL Studio | `PITCH.vst3` | `~/Library/Audio/Plug-Ins/VST3/` |
| Logic Pro | `PITCH.component` | `~/Library/Audio/Plug-Ins/Components/` |

Reabre el host. En FL Studio actualiza la lista con Plugin Manager. En Logic comprueba PITCH en el Gestor de módulos y vuelve a verificarlo si es necesario. Conserva `BUILD.txt` y los informes de los validadores para identificar el build. Si macOS bloquea la carga, registra el mensaje exacto y conserva activadas las protecciones del sistema.

Para probar voces reales y comprobar el paso directo, sigue el [protocolo de validación](../../docs/qa/PITCH_MONITOR.md). En el repositorio privado está en `docs/qa/PITCH_MONITOR.md` en la revisión indicada por `BUILD.txt`.

Los identificadores AUv2 son `aufx / Ptch / Pmxt`. El VST3 usa el UID que iPlug2 deriva del código de fabricante `Pmxt` y el código de producto `Ptch`. Conserva los identificadores al evolucionar el plugin.
