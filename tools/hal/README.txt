Prueba breve en Ventura Intel (aproximadamente 10 segundos de audio)
Conecta el cargador y cierra los DAW y otras aplicaciones de audio. Se usará
la salida predeterminada, en silencio. El programa solicita temporalmente
44.1 kHz / 64 muestras. Déjalo terminar para restaurar la configuración.
Extrae el ZIP de GitHub. En Terminal, entra en la carpeta de la descarga.
Ejecuta:
  shasum -a 256 -c HAL.tar.gz.sha256 && tar -xzf HAL.tar.gz
  bash Probar-HAL.sh
Adjunta resultado-HAL-*.tar.gz al Issue 15 incluso si falla. Si macOS bloquea
el ejecutable, registra el aviso conservando la configuración de seguridad.
No requiere Xcode, micrófono ni instalar software.
